# Xử lý xung đột, giới hạn thử lại và thời gian chờ trong Redis

## 1. Vì sao thao tác Redis nguyên tử vẫn có thể phát sinh xung đột?

Redis là một hệ thống dữ liệu khóa–giá trị được dùng cho cache, bộ đếm, hàng đợi, session, replication và nhiều dịch vụ Java. Nhiều lệnh đơn như `INCR`, `HINCRBY`, `SET` hay `ZINCRBY` được thực thi nguyên tử trên Redis. Nhưng **một quy trình nghiệp vụ gồm nhiều lệnh không tự động nguyên tử**.

Giả sử tồn kho sản phẩm đang là 1. Hai request A và B cùng đặt mua một sản phẩm:

```text
Thời điểm     Request A                Request B              Redis
---------------------------------------------------------------------
T1            GET stock:42 -> 1                               1
T2                                     GET stock:42 -> 1        1
T3            Tính 1 - 1 = 0                                  1
T4                                     Tính 1 - 1 = 0           1
T5            SET stock:42 0                                  0
T6                                     SET stock:42 0           0
```

Cuối cùng `stock:42 = 0`, nhưng **hai request đều có thể nghĩ rằng đã đặt mua thành công**, dù chỉ có một sản phẩm. Đây là lỗi *lost update* hoặc kiểm tra–rồi–thực hiện (*check-then-act race*), không phải Redis thực thi nửa chừng một lệnh `SET`.

Những lỗi tương tự xuất hiện trong:

- Đổi trạng thái đơn hàng chỉ khi trạng thái hiện tại là `PENDING`.
- Giảm quota, giữ chỗ, giới hạn số phiên đăng nhập cùng lúc.
- Cập nhật một String chứa JSON bằng chu trình `GET → parse → SET`.
- Đọc `ZSCORE` rồi ghi lại score bằng `ZADD` khi nhiều client đồng thời sửa.
- Lập lịch retry job hoặc gia hạn TTL qua nhiều bước.

Để giải quyết, cần kết hợp **cơ chế chống xung đột**, **chính sách thử lại có giới hạn**, **thời gian chờ hợp lý** và **idempotency**. Retry không đúng cách có thể gây hại hơn cả việc trả lỗi.

**Sau bài này, người học có thể:**

1. Phân biệt xung đột dữ liệu, lỗi thực thi, lỗi mạng và kết quả chưa rõ.
2. Thực hiện optimistic locking bằng `WATCH`/`MULTI`/`EXEC`.
3. Chọn lệnh nguyên tử hoặc Lua/Redis Functions khi không cần round-trip đọc–sửa–ghi.
4. Thiết kế `maxAttempts`, exponential backoff, jitter và **deadline tổng** cho retry.
5. Phân biệt thời gian chờ phía Redis client với deadline nghiệp vụ và blocking commands.
6. Xử lý đúng tình huống lệnh có thể đã được áp dụng nhưng client mất phản hồi.
7. Đưa các nguyên tắc này vào Java Lettuce, Redis Cluster và hệ thống thực.

## 2. Phân loại tình huống trước khi quyết định có retry

Không phải mọi lỗi đều đáng thử lại.

| Tình huống | Dấu hiệu điển hình | Có nên retry? |
| --- | --- | --- |
| **Xung đột optimistic locking** | `EXEC` không thực thi vì key đã được `WATCH` bị thay đổi. | Có thể thử lại **toàn bộ** thao tác, sau khi đọc trạng thái mới, với giới hạn. |
| **Sai điều kiện nghiệp vụ** | Tồn kho đã 0, order không còn `PENDING`. | Thường **không retry**; trả kết quả nghiệp vụ phù hợp. |
| **Lỗi cú pháp/kiểu dữ liệu** | `WRONGTYPE`, số không hợp lệ, lệnh không được hỗ trợ. | Không retry y nguyên; cần sửa đầu vào/mô hình dữ liệu. |
| **Quá tải tạm thời** | Lỗi kết nối nhất thời, failover hoặc tình trạng tải cao. | Retry có giới hạn, backoff; cần xét tính an toàn của thao tác. |
| **Client timeout sau khi gửi lệnh** | Không nhận được phản hồi trong thời hạn. | **Chưa biết lệnh có thực thi hay không**; không retry mù lệnh không idempotent. |
| **Không thể định tuyến trong Cluster** | `MOVED`, `ASK`, `CROSSSLOT`, thay đổi topology. | Client cluster-aware có thể xử lý chuyển hướng; `CROSSSLOT` do thiết kế sai không tự hết. |
| **Lỗi sau khi một lệnh trong transaction đã chạy** | Một reply trong `EXEC` là error. | Không được mặc định rollback toàn bộ; cần xác minh trạng thái trước hành động tiếp theo. |

Điểm quan trọng là phân biệt **có bằng chứng Redis chưa ghi** với **không biết Redis đã ghi hay chưa**. Nếu `EXEC` trả kết quả abort do WATCH, client biết các lệnh trong transaction **không được thực thi**. Nếu socket đứt ngay sau khi gửi `EXEC`, client **không biết** transaction đã commit hay chưa.

## 3. Redis transaction bảo đảm gì và không bảo đảm gì?

Redis dùng các lệnh:

```redis
MULTI
SET lab:tx:status APPROVED
INCR lab:tx:updates
EXEC
```

Các lệnh sau `MULTI` được đưa vào hàng đợi; `EXEC` thực thi chúng tuần tự, không cho các lệnh của client khác xen giữa những lệnh thuộc transaction đang thực thi.

**Những bảo đảm cần ghi nhớ:**

- Các lệnh trong transaction được thực thi theo thứ tự đã xếp hàng.
- Một lệnh từ client khác không được chen vào **giữa** các lệnh trong `EXEC`.
- `WATCH` cho phép kiểm tra optimistic rằng các key theo dõi chưa bị sửa từ lúc theo dõi tới `EXEC`.

**Những điều không được tự suy diễn:**

- `MULTI`/`EXEC` **không có rollback kiểu SQL** nếu một lệnh gặp lỗi lúc thực thi. Những lệnh khác có thể đã chạy hoặc tiếp tục chạy.
- `MULTI`/`EXEC` không biến các thay đổi ở SQL, Kafka, HTTP hoặc hệ thống khác thành một giao dịch phân tán.
- `MULTI` không tự chống lost update nếu client đã `GET` **trước** transaction rồi dựa trên dữ liệu cũ để `SET`.
- Việc client nhận được phản hồi từ Redis không đồng nghĩa thay đổi đã bền vững trên mọi replica/đĩa.

### Lỗi lúc queue khác lỗi lúc EXEC

Nếu một lệnh có lỗi cú pháp hoặc không thể xếp hàng, Redis hiện đại sẽ đánh dấu transaction lỗi và `EXEC` từ chối thực thi transaction đó. **Nhưng nếu lệnh đã được xếp hàng hợp lệ rồi gặp lỗi lúc thực thi**, ví dụ thao tác sai kiểu trên một key, transaction không tự hoàn tác các lệnh khác.

Ví dụ minh họa trên key thử nghiệm:

```redis
SET lab:tx:string "abc"
MULTI
INCR lab:tx:counter
LPUSH lab:tx:string "item"
EXEC
```

`LPUSH` lên một String có thể trả `WRONGTYPE` **trong kết quả EXEC**, trong khi `INCR` trên `lab:tx:counter` có thể đã tăng thành công. Vì vậy phải **kiểm tra từng reply của transaction**, chứ không chỉ thấy `EXEC` có dữ liệu là coi tất cả đều thành công.

## 4. WATCH: phát hiện key bị thay đổi trước khi ghi

`WATCH` triển khai optimistic locking bằng cách theo dõi các key. Nếu một key được theo dõi bị thay đổi trước khi `EXEC`, Redis sẽ **hủy thực thi các lệnh trong transaction**.

```redis
WATCH key1 [key2 ...]
```

Luồng cơ bản:

```text
Client A                         Redis                          Client B
   |                               |                                |
   |---- WATCH stock:42 ---------->|                                |
   |---- GET stock:42 ------------>|                                |
   |<--- "1" ----------------------|                                |
   |                               |<------ SET stock:42 0 ---------|
   |---- MULTI ------------------->|                                |
   |---- SET stock:42 0 ---------->| (QUEUED)                       |
   |---- EXEC -------------------->|                                |
   |<--- nil (aborted) ------------|                                |
   |                               |                                |
   +-- Đọc lại dữ liệu, không      |                                |
       tuyên bố đặt hàng thành công|                                |
```

Trong trường hợp này, `EXEC` không chạy lệnh `SET` của client A; client phải **bắt đầu lại từ `WATCH` và `GET`**. Không dùng giá trị `1` đã đọc ở lần trước để ghi tiếp.

**WATCH gắn với kết nối Redis**, không phải một biến Java toàn cục và không phải một lock dành riêng cho key. Nó **không ngăn** client B ghi; nó chỉ làm client A phát hiện đã có thay đổi và không thực thi transaction dựa trên dữ liệu cũ.

Theo ngữ nghĩa Redis hiện đại, những thay đổi của key được theo dõi, bao gồm cập nhật, xóa, hết hạn hoặc eviction, có thể khiến transaction abort. Với hết hạn key, hành vi đã được điều chỉnh từ Redis **6.0.9**; cần kiểm tra phiên bản nếu vận hành Redis rất cũ.

## 5. Quy trình optimistic update đúng từng bước

Giả sử muốn chuyển trạng thái đơn hàng từ `PENDING` sang `APPROVED` chỉ khi trạng thái hiện tại còn `PENDING`.

**Bước 1 — Theo dõi rồi đọc:**

```redis
WATCH lab:order:42:status
GET lab:order:42:status
```

Nếu kết quả là `PENDING`, tiếp tục. Nếu không, trả lỗi/nhánh nghiệp vụ phù hợp và gọi `UNWATCH` khi không định thực hiện transaction.

**Bước 2 — Xếp hàng thay đổi:**

```redis
MULTI
SET lab:order:42:status APPROVED
EXEC
```

Nếu `EXEC` thành công và các reply hợp lệ, trạng thái được chuyển. Nếu `EXEC` bị hủy do WATCH, **không đổi trạng thái**, kiểm tra ngân sách retry rồi đọc lại từ đầu.

### Thực hành xung đột bằng hai phiên redis-cli

Khởi tạo riêng:

```redis
SET lab:tx:race PENDING
```

**Terminal A:**

```redis
WATCH lab:tx:race
GET lab:tx:race
```

**Terminal B (trong lúc A chưa EXEC):**

```redis
SET lab:tx:race CANCELLED
```

**Terminal A:**

```redis
MULTI
SET lab:tx:race APPROVED
EXEC
GET lab:tx:race
```

Kết quả kỳ vọng: `EXEC` báo transaction bị abort (thường là **nil** khi dùng redis-cli), và trạng thái vẫn là `CANCELLED`. Terminal A **không** được gửi lại `SET APPROVED` một cách vô điều kiện.

### WATCH, UNWATCH và DISCARD

- `UNWATCH` bỏ theo dõi key khi ứng dụng quyết định không tiếp tục transaction.
- `EXEC` hoặc `DISCARD` kết thúc transaction và giải phóng trạng thái WATCH tương ứng.
- `DISCARD` dùng khi đã vào `MULTI` nhưng muốn hủy queue **trước** `EXEC`.
- Không dùng lại kết nối còn ở trạng thái WATCH/MULTI không xác định cho request khác; khi lỗi mạng/timeout, nên đóng hoặc reset kết nối theo hướng dẫn client.

Nếu dùng connection pool, một request phải **độc quyền sử dụng một kết nối** từ `WATCH` đến `EXEC`/`UNWATCH`. Không chia sẻ cùng kết nối Redis đồng bộ cho nhiều luồng để làm các transaction WATCH xen kẽ.

## 6. Khi nào retry là đúng và khi nào phải dừng?

Một retry chỉ hợp lý khi có đủ ba điều kiện:

1. **Nguyên nhân có khả năng tự hết:** key bị client khác sửa và việc thử lại trên trạng thái mới vẫn hợp lệ.
2. **Lần thử trước có kết quả rõ ràng:** transaction abort được xác nhận, hoặc thao tác được thiết kế idempotent để retry an toàn.
3. **Còn ngân sách:** số lần thử và deadline tổng chưa hết.

Ví dụ cách xử lý với optimistic update:

```text
ATTEMPT
  -> WATCH
  -> READ + VALIDATE business condition
       - condition false -> STOP: BUSINESS_REJECTION
  -> MULTI / WRITE / EXEC
       - EXEC succeeded -> STOP: SUCCESS
       - EXEC aborted by WATCH -> BACKOFF and RETRY from WATCH
       - EXEC returned command error -> STOP/RECONCILE, do not assume rollback
       - client timed out after send -> STOP: UNKNOWN_OUTCOME or verify safely
```

**Đừng retry một transaction bị từ chối bởi nghiệp vụ.** Nếu quota đã hết, việc chờ 10 ms rồi gửi lại cùng yêu cầu không làm quota xuất hiện; nó chỉ tạo thêm tải. Chỉ khi chính nghiệp vụ định nghĩa được việc chờ quota được bổ sung (ví dụ có thời hạn refill) mới có thể chuyển sang một hàng đợi/chính sách chờ khác.

### Bảng quyết định cho tầng ứng dụng

| Kết quả của một lần thử | Hành động khuyến nghị |
| --- | --- |
| `EXEC` abort vì WATCH | Re-read, backoff có jitter và thử lại trong ngân sách. |
| Điều kiện nghiệp vụ không đạt | Dừng, trả lỗi nghiệp vụ; không chạy transaction vô ích. |
| Syntax error, WRONGTYPE, validation error | Dừng và sửa nguyên nhân; không retry y nguyên. |
| Timeout trước khi có bằng chứng gửi lệnh | Có thể retry theo chính sách transport; không được tự suy rằng chắc chắn chưa gửi. |
| Timeout/mất kết nối **sau khi gửi** lệnh ghi hoặc EXEC | Kết quả không xác định; cần idempotency/đọc trạng thái đáng tin trước khi quyết định. |
| Redis đang failover | Reconnect/refresh topology nếu client hỗ trợ, giới hạn retry và xem tính an toàn ghi. |
| Đã hết deadline hoặc maxAttempts | Dừng, trả lỗi overload/conflict phù hợp và ghi metric. |

## 7. Giới hạn số lần thử: maxAttempts không phải retry vô hạn

Khi 100 request tranh chấp một key nóng, retry ngay lập tức có thể biến 100 request thành hàng nghìn lần đọc và `EXEC` abort. Hiện tượng này làm tăng tải Redis, độ trễ p99, số kết nối đang bận và tỉ lệ lỗi — một kiểu **retry storm**.

Một chính sách thực dụng gồm hai giới hạn độc lập:

```text
maxAttempts = 5                 # Tối đa 5 lần thực hiện, gồm cả lần đầu
overallDeadline = 500 ms       # Tổng ngân sách từ lúc bắt đầu đến lúc dừng
```

Các số này **chỉ là ví dụ**, phải chọn theo SLO, số round-trip, độ trễ mạng và giá trị nghiệp vụ. Nếu hết 500 ms sau lần thứ hai, **không cố đủ năm lần**. Nếu đã thử đủ năm lần sau 100 ms, **không tiếp tục chỉ vì còn deadline**.

Đếm attempt cần nhất quán:

```text
attempt = 1  (lần đầu)
attempt = 2  (retry thứ nhất)
...
attempt = 5  (lần cuối)
```

Không nhầm `maxRetries=5` (thường nghĩa là một lần đầu + năm lần thử lại) với `maxAttempts=5` (năm lần **tổng cộng**). Trong thư viện Java, tên tùy chọn và cách đếm có thể khác, cần đọc hợp đồng của client sử dụng.

### Chia ngân sách giữa các tầng

Một request API có thể đi qua:

```text
HTTP reverse proxy -> Java API -> Redis client -> Redis server
```

Nếu proxy cho phép tối đa 800 ms nhưng riêng Redis client mỗi attempt có timeout 1.000 ms và retry năm lần, request có thể đã bị client HTTP hủy trong lúc Java vẫn tiêu tốn tài nguyên. Hãy xác định **deadline end-to-end** rồi giới hạn riêng từng thao tác Redis ở mức nhỏ hơn thời gian còn lại.

Quy tắc: `attemptTimeout <= remainingDeadline`, đồng thời để lại ngân sách cho xử lý và trả kết quả. Không thiết kế nhiều lớp retry độc lập mà không có điều phối; nếu HTTP gateway, Java SDK và Redis client đều thử lại ba lần, số request thực có thể phình rất nhanh.

## 8. Exponential backoff và jitter để giảm xung đột

Sau `EXEC` bị abort do WATCH, gửi lại ngay thường khiến những client cùng tranh chấp **va chạm lần nữa**. Backoff tạo khoảng cách giữa các lần thử.

Một công thức thường gặp:

```text
capForAttempt = min(maxBackoff, baseDelay × 2^(attempt - 1))
sleep = random(0, capForAttempt)      # Full jitter
```

Ví dụ `baseDelay = 10 ms`, `maxBackoff = 160 ms`:

| Attempt vừa thất bại | Trần backoff | Khoảng delay ngẫu nhiên |
| --- | ---: | --- |
| 1 | 10 ms | 0–10 ms |
| 2 | 20 ms | 0–20 ms |
| 3 | 40 ms | 0–40 ms |
| 4 | 80 ms | 0–80 ms |
| 5 | 160 ms | 0–160 ms |

**Full jitter** làm giảm khả năng nhiều client thức dậy cùng một thời điểm. Đối với latency-sensitive API, một số hệ thống dùng equal jitter hoặc decorrelated jitter; chọn theo số liệu thay vì coi một biến thể là tối ưu tuyệt đối.

Lưu ý:

- **Không ngủ sau attempt cuối** khi chắc chắn sẽ không retry.
- Delay phải **bị cắt bởi deadline còn lại**, không được ngủ vượt thời hạn toàn request.
- Không giữ `WATCH` hoặc transaction mở trong lúc backoff. Sau `EXEC` abort, kết thúc attempt rồi mới chờ.
- Không giữ một kết nối Redis từ pool chỉ để `Thread.sleep` nếu có thể trả kết nối về pool hoặc dùng kết nối khác cho attempt kế tiếp.
- Trong hệ thống reactive, tránh `Thread.sleep` trên event-loop; dùng scheduler/timer bất đồng bộ của framework.

Backoff giúp **giảm va chạm**, không giải quyết thiết kế một hot key có contention quá cao. Nếu phần lớn request vẫn abort, hãy xem lại cấu trúc dữ liệu và kiến trúc ghi.

## 9. Thời gian chờ: ba đồng hồ khác nhau

**Timeout** không phải một giá trị duy nhất.

| Loại thời gian | Bắt đầu/kết thúc khi nào? | Đặc điểm |
| --- | --- | --- |
| **Connection timeout** | Thời gian mở kết nối TCP/TLS. | Không phản ánh độ dài một transaction trên kết nối đã mở. |
| **Command timeout** | Thời gian client chờ phản hồi của một Redis command. | Hết thời gian không chứng minh server chưa thực hiện lệnh. |
| **Deadline nghiệp vụ** | Toàn bộ khoảng thời gian dành cho một request/workflow. | Phải bao gồm mọi lần thử, backoff, xử lý Java và round-trip khác. |

Ví dụ:

```text
Overall deadline: 500 ms

Attempt 1: WATCH + GET + EXEC  ---- 65 ms -> CONFLICT
Backoff                         ----  8 ms
Attempt 2: WATCH + GET + EXEC  ---- 78 ms -> CONFLICT
Backoff                         ---- 19 ms
Attempt 3: WATCH + GET + EXEC  ---- 75 ms -> SUCCESS
Java validation/response        ---- 20 ms

Total = 265 ms, còn trong deadline.
```

Nếu một command bị timeout ở giữa, client không nên tự coi transaction đã rollback. Có thể một `EXEC` đã chạy xong nhưng phản hồi đến quá muộn hoặc bị mất do kết nối lỗi.

### Blocking commands là trường hợp riêng

Các lệnh chặn như `BLPOP`, `BRPOP`, `XREAD BLOCK` hoặc `BZPOPMIN` được dùng để **chờ dữ liệu**. Giá trị thời gian chờ của chính lệnh Redis khác với timeout phía Java client. Nếu server được yêu cầu chờ 30 giây nhưng Java client timeout sau 2 giây, caller có thể nhận lỗi sớm hơn mong muốn.

Đây không phải cách giữ `WATCH` hay kéo dài transaction để chờ điều kiện nghiệp vụ. Đối với queue, hãy chọn timeout blocking phù hợp, quản lý kết nối chờ riêng và xử lý việc dừng/đóng kết nối có kiểm soát.

## 10. Timeout sau lệnh ghi: tình huống kết quả không xác định

Ví dụ client gửi:

```redis
INCR billing:requests
```

Sau đó kết nối đứt trước khi nhận kết quả:

```text
Java                    Network                    Redis
 | --- INCR key ---------->|-------------------------->|
 |                         |                    counter tăng 1
 |<------ response mất ----X<--------------------------|
 | timeout                 |                           |
```

Nếu Java tự retry `INCR`, counter **có thể tăng hai lần**. Lệnh Redis `INCR` là nguyên tử, nhưng không **idempotent** khi lặp lại một request.

### Các cấp độ kết quả

- **Confirmed success:** nhận được reply thành công và đã kiểm tra trạng thái cần thiết.
- **Confirmed conflict/abort:** `EXEC` báo abort do WATCH, các lệnh đã queue không chạy.
- **Confirmed business rejection:** đọc trạng thái và thấy điều kiện không đạt, không gửi ghi.
- **Unknown outcome:** đã gửi hoặc có thể đã gửi thao tác ghi nhưng không biết server có thực thi hay không.

Với **unknown outcome**, không gán nhãn “fail, hoàn toàn chưa ghi” nếu chưa xác minh. Cần trả trạng thái phù hợp cho caller, ghi trace/operation ID, đối soát hoặc áp dụng idempotency.

**Đọc lại một giá trị không phải lúc nào cũng đủ để biết request nào đã ghi.** Nếu hai request hợp lệ đều có thể đặt `status=APPROVED`, việc đọc lại `APPROVED` không chứng minh request của mình là request đã thành công. Nghiệp vụ cần ID hoặc dấu vết riêng nếu phải phân biệt nguồn thay đổi.

## 11. Idempotency: nền tảng cho retry an toàn

Một thao tác được xem là idempotent khi gửi lại **cùng yêu cầu** không tạo thêm tác dụng nghiệp vụ sau lần đầu thành công.

Ví dụ:

| Thao tác | Lặp lại có thể làm gì? | Gợi ý |
| --- | --- | --- |
| `SET key "APPROVED"` | Giá trị cuối vẫn `APPROVED` nhưng có thể làm thay đổi TTL/hook khác. | Gần idempotent ở mức giá trị; không đủ bảo đảm workflow ngoài Redis. |
| `INCR key` | Tăng thêm mỗi lần. | Không idempotent; cần request ID/dedup. |
| `LPUSH queue job` | Có thể tạo job trùng. | Dùng event ID và quy trình chống trùng theo nghiệp vụ. |
| `HINCRBY quota used 1` | Tăng thêm mỗi lần. | Bắt buộc quản lý retry cho thao tác tính phí/quota. |
| `SADD members user:42` | Đặt cùng member nhiều lần không làm Set tăng phần tử. | Idempotent về membership, nhưng không bao trùm các side effect khác. |

### Thiết kế request ID

Ứng dụng cấp một `operationId` ổn định cho **một** hành động nghiệp vụ, ví dụ `approve:order-42:req-abc`. Các attempt retry phải **dùng lại operationId**, không tạo một ID mới mỗi lần.

Một thiết kế điển hình:

```text
Client -> (operationId, payload) -> Redis/service

Nếu operationId đã xử lý:
    trả kết quả đã lưu hoặc trạng thái hiện có có thể xác minh
Nếu chưa:
    kiểm tra điều kiện
    áp dụng thay đổi và ghi receipt/dedup marker trong cùng đơn vị nguyên tử phù hợp
    trả kết quả
```

**Chỉ gọi `SET dedup:key 1 NX EX 300` rồi thực hiện `INCR` ở lệnh thứ hai không phải một quy trình exactly-once an toàn.** Nếu chương trình chết giữa hai bước, marker có thể tồn tại trong khi hiệu ứng chưa được áp dụng; nếu làm ngược lại, hiệu ứng có thể xảy ra nhưng marker chưa ghi.

Khi cần tác vụ nhiều bước, có thể cân nhắc transaction/script có kiểm tra và ghi trạng thái **trong cùng Redis**, hoặc cơ chế idempotent dựa trên database có ràng buộc duy nhất. Redis Lua/script là nguyên tử đối với tương tác client khác, nhưng **không rollback các lệnh đã chạy nếu script gặp lỗi runtime sau đó**; phải validate trước những thao tác có thể thất bại.

TTL của marker cần bao phủ thời gian retry và thời gian có thể nhận duplicate. **Hết hạn marker sớm** có thể làm một request cũ được thực hiện lại. Không gắn nhãn exactly-once cho hệ thống chỉ vì có một Redis lock hoặc một marker TTL.

## 12. Khi nào chọn lệnh nguyên tử, WATCH hay Lua/Redis Functions?

Trước khi viết nhiều lệnh cùng retry phức tạp, hãy kiểm tra Redis có sẵn **một lệnh mô tả đúng invariant** không.

| Nhu cầu | Hướng ưu tiên | Lý do |
| --- | --- | --- |
| Tăng bộ đếm nguyên | `INCR`/`INCRBY`, `HINCRBY`. | Một lệnh, không bị lost update do GET→SET. |
| Cộng điểm Sorted Set | `ZINCRBY`. | Điều chỉnh score trong một thao tác Redis. |
| Chỉ ghi khi key chưa tồn tại | `SET key value NX`. | Kiểm tra điều kiện và ghi trên server trong một lệnh. |
| Thay một trạng thái nếu giá trị cũ phù hợp | `WATCH` + `GET` + `MULTI`/`EXEC`, hoặc script/CAS khi phù hợp. | Bảo vệ read–modify–write. |
| Kiểm tra nhiều field rồi cập nhật một/một nhóm key | Lua/Redis Functions hoặc transaction WATCH. | Đưa kiểm tra và ghi về server, giảm race; cần thiết kế lỗi đúng. |
| Giao dịch có SQL và Redis | Source of truth + outbox/saga/idempotency. | Redis transaction không bao trùm SQL. |

### Ví dụ Lua kiểm tra rồi cập nhật một key

Nếu cần đổi trạng thái từ `PENDING` sang `APPROVED`, một script đơn giản có thể gom kiểm tra và ghi:

```lua
-- KEYS[1] = order status key
-- ARGV[1] = expected status
-- ARGV[2] = new status
local current = redis.call('GET', KEYS[1])
if current ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'KEEPTTL')
return 1
```

Ví dụ gọi bằng Redis CLI với mã Lua một dòng:

```redis
SET lab:order:lua PENDING EX 300
EVAL "local s=redis.call('GET',KEYS[1]); if s~=ARGV[1] then return 0 end; redis.call('SET',KEYS[1],ARGV[2],'KEEPTTL'); return 1" 1 lab:order:lua PENDING APPROVED
```

Script chạy nguyên tử đối với các client Redis khác, không có khoảng trống giữa `GET` và `SET`. Ở bản Redis hỗ trợ `KEEPTTL`, script giữ hạn hiện có của key.

**Nhưng:** nếu client mất phản hồi ngay sau khi gửi `EVAL`, kết quả vẫn có thể không xác định. Script này trả 0 cho cả trường hợp đã được một request khác chuyển trạng thái **và** trường hợp request trước của chính mình đã thành công. Muốn xác định từng operation cần thiết kế receipt/idempotency riêng.

Script dài hoặc vòng lặp quá lớn có thể chặn Redis và làm tăng latency của các client khác. Trên Redis Cluster, các key mà script truy cập phải được khai báo/định tuyến theo ràng buộc slot và không nên phát sinh tên key bất ngờ bên trong script.

## 13. Distributed lock không thay thế concurrency control

Đôi khi hệ thống chọn lock:

```redis
SET lab:lock:order:42 token-unique NX PX 5000
```

`NX` giúp chỉ tạo lock khi key chưa tồn tại; `PX` đặt lease 5 giây, tránh giữ lock vô hạn nếu process chết. Nhưng đây **không** phải bảo đảm mọi thao tác luôn an toàn:

- Người giữ lock có thể bị dừng GC lâu hơn 5 giây. Lease hết hạn, client khác lấy lock mới trong khi client cũ sau đó vẫn tiếp tục ghi.
- Xóa lock bằng `DEL key` vô điều kiện có thể xóa **lock của người khác** nếu lease cũ đã hết hạn và lock được cấp lại.
- Phải so sánh token của chính mình trước khi xóa, thông qua script/primitive nguyên tử được kiểm chứng.
- Nếu tài nguyên ngoài Redis cần bảo vệ nghiêm ngặt, có thể cần **fencing token**/version được hệ thống tài nguyên kiểm tra, chứ không chỉ tin vào Redis lease.

Lock phân tán và retry nên có **lock acquisition timeout**, lease duration, hạn chờ tổng và đường giải phóng trên mọi nhánh. Nếu tất cả request liên tục chờ cùng một lock nóng, kiến trúc vẫn có nguy cơ thành cổ chai.

Không sử dụng lock khi một `HINCRBY` hoặc `ZINCRBY` đơn lẻ đã giải quyết được bài toán. Lock tăng số round-trip, độ phức tạp failure mode và tải vận hành.

## 14. Redis Cluster, failover và độ bền của kết quả ghi

### Transaction trong Cluster

Redis Cluster phân phối key theo **hash slot**. Các key thuộc một transaction hoặc script nhiều key phải thỏa điều kiện cùng slot theo cơ chế và phiên bản triển khai. Ví dụ:

```text
order:{42}:status
order:{42}:revision
order:{42}:receipt:req-abc
```

Hash tag `{42}` đưa các key về cùng slot. Nhưng nếu mọi key của toàn hệ thống dùng một tag chung, tải có thể bị dồn vào một primary. Thiết kế slot phải phục vụ cả **tính nguyên tử** lẫn **phân phối tải**.

`CROSSSLOT` là dấu hiệu cần sửa mô hình key/transaction, không phải lỗi tạm thời để retry nhiều lần. `MOVED`/`ASK` khi thay đổi topology nên được cluster-aware client xử lý theo cơ chế hỗ trợ. Nếu server đang failover, đừng mặc định kết quả lệnh ghi đã rõ sau timeout hoặc chuyển kết nối.

### Thành công trước client không đồng nghĩa đã durable mọi nơi

Redis replication thường **bất đồng bộ**. Một lệnh ghi/transaction được primary xác nhận có thể chưa được replica khác áp dụng khi xảy ra sự cố. Các lệnh như `WAIT` và `WAITAOF` (khi phiên bản hỗ trợ) có thể tăng mức xác nhận replication/persistence theo hợp đồng riêng, nhưng **không biến Redis thành hệ thống giao dịch phân tán có bảo đảm không mất dữ liệu trong mọi sự cố**.

Đối với trạng thái tiền tệ, tồn kho cốt lõi hay audit bắt buộc, cần xác định nguồn dữ liệu có durability đáp ứng yêu cầu, cùng RPO/RTO, idempotency và kịch bản recovery. Redis có thể là cache, coordinator hoặc một phần workflow, không mặc định là sổ cái chính xác tuyệt đối.

## 15. Java Lettuce: thử lại transaction WATCH có giới hạn

Ví dụ dùng Lettuce đồng bộ với một key String chứa trạng thái đơn hàng. Mỗi attempt dùng **một kết nối riêng** để tránh trạng thái WATCH/MULTI bị xen bởi thao tác khác; `RedisClient` được tái sử dụng. Trong production có thể dùng pool kết nối chuyên dụng cho transaction thay vì mở kết nối mới cho mỗi attempt.

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;

import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public class WatchRetryExample {
    enum Outcome { UPDATED, PRECONDITION_FAILED, CONFLICT_EXHAUSTED }

    static Outcome approve(RedisClient client, String key)
            throws InterruptedException {
        final int maxAttempts = 5;
        final long deadline = System.nanoTime()
                + TimeUnit.MILLISECONDS.toNanos(500);

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            if (System.nanoTime() >= deadline) {
                return Outcome.CONFLICT_EXHAUSTED;
            }

            // Kết nối phải dành riêng cho toàn bộ WATCH -> EXEC.
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                var redis = connection.sync();
                redis.watch(key);
                String current = redis.get(key);

                if (!"PENDING".equals(current)) {
                    redis.unwatch();
                    return Outcome.PRECONDITION_FAILED;
                }

                redis.multi();
                redis.set(key, "APPROVED");
                TransactionResult txResult = redis.exec();

                if (!txResult.wasDiscarded()) {
                    // Một lệnh SET duy nhất đã được xếp hàng ở ví dụ.
                    Object setReply = txResult.get(0);
                    if (!"OK".equals(String.valueOf(setReply))) {
                        throw new IllegalStateException(
                                "Unexpected EXEC reply: " + setReply);
                    }
                    return Outcome.UPDATED;
                }
                // EXEC abort do WATCH: chưa thực hiện SET của attempt.
            }

            if (attempt == maxAttempts) break;

            long remainingMs = TimeUnit.NANOSECONDS.toMillis(
                    deadline - System.nanoTime());
            if (remainingMs <= 0) break;

            // Full jitter: cap tăng theo attempt nhưng không vượt 80 ms.
            long capMs = Math.min(80L, 10L << (attempt - 1));
            long sleepMs = ThreadLocalRandom.current()
                    .nextLong(Math.min(capMs, remainingMs) + 1);
            Thread.sleep(sleepMs);
        }
        return Outcome.CONFLICT_EXHAUSTED;
    }

    public static void main(String[] args) throws InterruptedException {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        try {
            // Dùng Redis thử nghiệm và khởi tạo key ở bước chuẩn bị riêng.
            System.out.println(approve(client, "lab:order:42:status"));
        } finally {
            client.shutdown();
        }
    }
}
```

**Điểm quan trọng của ví dụ:**

- `maxAttempts` và deadline được kiểm tra độc lập.
- Khi điều kiện không còn `PENDING`, dừng ngay và gọi `UNWATCH`, không tự ghi đè.
- Retry **chỉ** khi `EXEC` trả trạng thái discarded do WATCH, không retry tự động mọi exception.
- `WATCH`/`GET`/`MULTI`/`EXEC` chạy trên cùng một connection, không chia sẻ với request khác.
- `Thread.sleep` chỉ nằm giữa attempts và có jitter; không giữ kết nối Redis lúc chờ.
- Nếu Redis client ném timeout/lỗi kết nối trong quá trình gửi/đọc `EXEC`, exception được **đẩy ra ngoài**, không biến thành conflict rồi tự thử lại. Caller cần xử lý **unknown outcome** riêng.

Đây là ví dụ giáo dục để làm rõ cơ chế, chưa phải một workflow approval hoàn chỉnh: nó chưa ghi operation ID, audit, SQL, thông báo hay biện pháp bền vững khác. `CONFLICT_EXHAUSTED` là tên outcome khi hết attempt/deadline, không có nghĩa Redis đã từ chối vì một quy tắc nghiệp vụ.

### Khi dùng hệ thống reactive

Không dùng vòng `Thread.sleep` trên Netty event loop hoặc reactor thread. Hãy dùng retry operator với backoff/jitter có điều kiện, deadline được truyền từ request và cấu hình scheduler phù hợp. Đừng để retry operator tự động bắt mọi `Throwable` rồi gửi lại một lệnh `INCR` có thể đã được áp dụng.

## 16. Thiết kế API và quan sát contention

Một dịch vụ có thể phân biệt các kết quả ở tầng HTTP/API:

| Outcome nội bộ | Cách trả về gợi ý | Vì sao |
| --- | --- | --- |
| Commit thành công có xác nhận | 200/204 hoặc trạng thái nghiệp vụ phù hợp. | Có kết quả rõ. |
| Điều kiện cập nhật không còn đúng | 409 Conflict hoặc 412 Precondition Failed theo API contract. | Caller cần đọc lại/trình bày trạng thái mới. |
| WATCH conflict lặp tới giới hạn | 409/503 tùy chính sách; nếu quá tải có thể kèm `Retry-After`. | Tránh giữ request vô hạn. |
| Redis không khả dụng | 503 hoặc lỗi hạ tầng tương ứng. | Có thể retry sau, nhưng chỉ theo chính sách an toàn. |
| Unknown outcome sau gửi ghi | Trạng thái “đang xác minh”/operation ID hoặc lỗi được định nghĩa rõ. | Không tuyên bố thành công/thất bại chắc chắn khi chưa có bằng chứng. |

Mã HTTP cụ thể phụ thuộc hợp đồng sản phẩm; không có ánh xạ cứng duy nhất giữa `EXEC` abort và mọi API.

### Các metric nên ghi

- `redis_transaction_attempts_total`: tổng attempt, kể cả lần đầu.
- `redis_watch_conflicts_total`: số lần `EXEC` abort do WATCH.
- `redis_retry_exhausted_total`: số request hết ngân sách.
- `redis_unknown_outcome_total`: số thao tác ghi mất phản hồi, cần đối soát.
- `redis_command_timeout_total`: timeout theo loại lệnh.
- `redis_transaction_duration_seconds`: độ trễ từ đầu một attempt đến kết quả.
- `redis_request_deadline_exceeded_total`: số request hết deadline tổng.
- `redis_hot_key_conflict_rate`: tỷ lệ xung đột theo nhóm key/tenant đã được tổng hợp, không lộ key nhạy cảm.

Đối chiếu metric ứng dụng với `INFO commandstats`, latency của Redis, CPU và số kết nối. `INFO commandstats` không tự chỉ ra mọi nguyên nhân xung đột WATCH theo key; cần instrument ở client.

### Chẩn đoán khi contention cao

| Triệu chứng | Khả năng nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Abort `EXEC` tăng khi có nhiều request | Quá nhiều writer cùng thay một key. | Kiểm tra liệu một lệnh nguyên tử có đủ; cân nhắc phân shard/queue hóa ghi. |
| Retry nhiều nhưng throughput không tăng | Retry storm, hot key hoặc deadline quá ngắn. | Giảm attempt, thêm jitter, đặt admission control. |
| p99 cao mà Redis CPU chưa cao | Nhiều round-trip, mạng xa, connection pool chờ. | Đo thời gian WATCH/GET/EXEC và pool, gộp logic trên server khi phù hợp. |
| Timeout dù lệnh đã cập nhật dữ liệu | Reply bị trễ/mất hoặc client timeout thấp. | Xử lý unknown outcome, idempotency và điều chỉnh timeout theo SLO. |
| Dữ liệu bị sửa dù transaction báo error | Runtime error trong EXEC không rollback các lệnh trước. | Kiểm tra từng reply và phục hồi theo invariant; tránh lỗi trước khi ghi. |
| Kết quả sai sau failover | Ghi chưa replication/durable như kỳ vọng. | Xem cấu hình durability và recovery; xác định source of truth. |

## 17. Bài thực hành có kiểm chứng

Chỉ chạy trên Redis thử nghiệm với các key `lab:`. Với mỗi bài, **ghi rõ kết quả kỳ vọng và loại lỗi** trước khi thử.

### Bài A — Lost update không có WATCH

Khởi tạo:

```redis
SET lab:exercise:stock 1
```

Mở hai client. Cho cả hai đọc `GET lab:exercise:stock` trước khi bất kỳ client nào ghi, sau đó cùng `SET lab:exercise:stock 0`. Giải thích vì sao cả hai đều có thể tin rằng đã trừ được một đơn vị, dù số cuối chỉ là 0. Nêu điểm khác biệt giữa lost update và một lệnh `SET` không nguyên tử.

### Bài B — WATCH và transaction abort

Khởi tạo:

```redis
SET lab:exercise:approval PENDING
```

Client A `WATCH` và `GET`; client B `SET lab:exercise:approval CANCELLED`; client A `MULTI`, `SET ... APPROVED`, `EXEC`. Kết quả kỳ vọng: transaction A **không thực thi** và trạng thái vẫn là `CANCELLED`.

Sau đó chạy lại với key mới nhưng không có client B thay đổi. `EXEC` sẽ có thể commit; hãy đối chiếu hai loại phản hồi của `EXEC`.

### Bài C — Runtime error trong EXEC

```redis
SET lab:exercise:type "abc"
MULTI
INCR lab:exercise:counter
LPUSH lab:exercise:type value
EXEC
GET lab:exercise:counter
```

Giải thích vì sao `INCR` có thể đã thành công dù `LPUSH` báo `WRONGTYPE`. Từ đó, nêu vì sao không được coi Redis transaction như SQL transaction có rollback.

### Bài D — Backoff và deadline

Giả sử `maxAttempts=4`, deadline 250 ms. Một request có:

```text
attempt 1: 60 ms -> WATCH conflict
sleep 1:   15 ms
attempt 2: 70 ms -> WATCH conflict
sleep 2:   25 ms
attempt 3: 90 ms -> WATCH conflict
```

Tổng đã là **260 ms**. Có nên thực hiện attempt 4 không? Vì sao? Nếu backoff tiếp theo được tính là 40 ms nhưng deadline chỉ còn 10 ms, policy nên làm gì?

### Bài E — Timeout chưa rõ kết quả

Giả sử `INCR billing:requests` được server thực thi nhưng reply bị mất. Java nhận timeout và HTTP gateway gửi lại cùng request.

1. Nếu retry `INCR` vô điều kiện, counter thay đổi như thế nào?
2. Vì sao `INCR` nguyên tử không giải quyết idempotency?
3. Hãy đề xuất `operationId`, receipt/dedup và đơn vị cập nhật nguyên tử phù hợp.
4. Nếu dedup marker TTL hết trước khi gateway gửi lại, chuyện gì xảy ra?
5. Trường hợp có SQL và Redis, hệ thống nào đóng vai trò source of truth?

### Bài F — So sánh WATCH, script và lệnh nguyên tử

Thiết kế ba chức năng:

- Tăng tổng số lượt truy cập của người dùng.
- Đổi `PENDING → APPROVED` chỉ khi trạng thái còn `PENDING`.
- Ghi nhận việc đặt hàng và phát sự kiện ra hệ thống khác.

Hãy chọn `INCR`/`HINCRBY`, `WATCH` hoặc Lua/Redis Functions, và cơ chế idempotency/outbox tương ứng. Giải thích vì sao một Redis script không tự làm thao tác gửi HTTP/SQL trở thành transaction nguyên tử.

### Câu hỏi tự đánh giá

1. Vì sao `GET` rồi `SET` có thể mất cập nhật dù từng lệnh Redis đều nguyên tử?
2. `WATCH` khóa key cho client khác hay chỉ phát hiện thay đổi?
3. Khi `EXEC` bị abort do WATCH, có thể reuse giá trị đã `GET` ở attempt cũ không?
4. Sự khác nhau giữa lỗi queue trước `EXEC` và lỗi runtime bên trong `EXEC`?
5. Khi điều kiện nghiệp vụ đã sai, retry có tác dụng gì?
6. `maxAttempts` khác `maxRetries` như thế nào?
7. Vì sao cần cả số lần thử tối đa **lẫn** deadline tổng?
8. Full jitter làm giảm hiện tượng gì ở nhiều client?
9. Command timeout có chứng minh thao tác `INCR` chưa được chạy không?
10. Vì sao `SET dedup NX` rồi `INCR` thành hai lệnh độc lập chưa phải exactly-once?
11. Tại sao `DISCARD`/`UNWATCH` và việc giữ một kết nối riêng quan trọng?
12. Những rủi ro gì xảy ra khi lease của distributed lock hết hạn trong lúc người giữ lock vẫn chạy?
13. Redis Cluster yêu cầu gì nếu transaction phải thao tác nhiều key?
14. Một ghi đã được primary xác nhận có chắc đã nằm bền vững trên mọi replica/đĩa không?
15. Khi WATCH conflict xuất hiện liên tục tại một hot key, chiến lược dài hạn nên là gì?

## 18. Kết luận

**Xử lý xung đột trong Redis bắt đầu bằng việc chọn đúng đơn vị nguyên tử**: dùng `INCR`/`HINCRBY`/`ZINCRBY` khi có thể; dùng `WATCH` + `MULTI`/`EXEC` cho optimistic read–modify–write; cân nhắc Lua/Redis Functions khi cần kiểm tra và ghi trên server. `WATCH` không khóa dữ liệu mà chỉ làm `EXEC` abort khi có thay đổi cạnh tranh, vì vậy mỗi retry phải **đọc lại từ đầu**.

Một chính sách retry an toàn cần **phân loại lỗi**, có `maxAttempts`, deadline tổng, exponential backoff và jitter. Không retry những lỗi nghiệp vụ hay lập trình không thể tự hết. Đặc biệt, **timeout sau khi gửi lệnh không đồng nghĩa thao tác chưa thực hiện**: với lệnh không idempotent, phải có operation ID, cơ chế dedup/đối soát và nguồn dữ liệu đáng tin cậy.

Trong ứng dụng Java vận hành Redis Cluster, cần giữ `WATCH`/`EXEC` trên một kết nối riêng, kiểm tra từng reply, thiết kế hash slot phù hợp và đo contention/p95/p99. Sự nguyên tử của Redis **không tự mang lại rollback kiểu SQL, tính bền vững tuyệt đối hay exactly-once cho nhiều hệ thống**. Thiết kế đúng phải bao gồm concurrency control, recovery, TTL và trách nhiệm của nguồn dữ liệu chính.

### Tài liệu tham khảo

- Redis Docs — [Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/).
- Redis command reference — [WATCH](https://redis.io/docs/latest/commands/watch/), [MULTI](https://redis.io/docs/latest/commands/multi/), [EXEC](https://redis.io/docs/latest/commands/exec/), [DISCARD](https://redis.io/docs/latest/commands/discard/).
- Redis command reference — [SET](https://redis.io/docs/latest/commands/set/), [EVAL](https://redis.io/docs/latest/commands/eval/), [WAIT](https://redis.io/docs/latest/commands/wait/).
