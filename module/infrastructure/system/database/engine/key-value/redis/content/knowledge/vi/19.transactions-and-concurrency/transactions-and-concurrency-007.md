# So sánh giao dịch, lệnh đơn, pipeline và mã chạy phía máy chủ trong Redis

## 1. Tình huống mở đầu: nhiều client cùng thay đổi dữ liệu

Redis là hệ thống dữ liệu khóa–giá trị có các cấu trúc String, Hash, Set, Sorted Set, Streams, TTL, replication và clustering. Redis thường phục vụ nhiều kết nối đồng thời; cùng một thời điểm, ứng dụng Java có thể có hàng trăm request đọc hoặc cập nhật các key liên quan.

Hãy xét dịch vụ đặt chỗ lớp học với hai key:

~~~text
app:lab:class:{redis101}:remaining  = "1"
app:lab:class:{redis101}:enrolled   = Set chứa user ID
~~~

Hai học viên cùng đăng ký khi chỉ còn **một** chỗ. Nếu mỗi request thực hiện:

~~~text
GET remaining
Nếu remaining > 0:
    DECR remaining
    SADD enrolled userId
~~~

cả hai client có thể cùng đọc thấy `remaining=1` trước khi bất kỳ client nào giảm số chỗ. Kết quả là còn `-1` chỗ hoặc tình trạng đã đăng ký không khớp với số ghế.

Để xử lý đúng, phải phân biệt các cơ chế Redis:

- **Lệnh đơn**: một lệnh như `DECR`, `SADD`, `SET ... NX EX` được thực thi như một thao tác nguyên tử trong phạm vi Redis xử lý lệnh.
- **Pipeline**: gửi nhiều lệnh liên tiếp mà không chờ từng phản hồi để giảm chi phí mạng; **không** biến chúng thành một giao dịch nguyên tử.
- **Giao dịch**: `MULTI` / `EXEC` cho Redis thực thi một danh sách lệnh liên tiếp mà không xen lệnh client khác vào trong quá trình thực thi `EXEC`; có thể phối hợp `WATCH` để kiểm soát tranh chấp bằng optimistic locking.
- **Mã chạy phía máy chủ**: Redis Lua script qua `EVAL`/`EVALSHA` hoặc Redis Functions qua `FCALL` có thể thực hiện **kiểm tra điều kiện và cập nhật** trong một lượt thực thi ở server.

Các cơ chế có thể **kết hợp**. Ví dụ ứng dụng pipeline nhiều lệnh đọc không liên quan; hoặc pipeline chuỗi `MULTI`, các lệnh, `EXEC` để giảm round trip. Nhưng đặc tính đúng/sai của thao tác đến từ **lệnh và transaction/script**, không phải từ việc thư viện client gọi một API tên `pipeline`.

Sau bài này, bạn có thể:

1. Phân biệt atomicity, isolation, consistency ứng dụng, durability và latency mạng.
2. Chọn lệnh đơn khi Redis đã có primitive nguyên tử như `INCR` hay `SET NX EX`.
3. Hiểu `MULTI` / `EXEC`, `DISCARD`, `WATCH` và giới hạn **không tự rollback**.
4. Dùng pipeline đúng mục đích, cân nhắc batch, thứ tự phản hồi và bộ nhớ.
5. Thiết kế Lua script hoặc Redis Function ngắn để giải quyết check-then-write.
6. Nhận diện race condition, retry, timeout, TTL, cluster hash slot và key ownership.
7. Đưa ví dụ Java/Jedis vào một thiết kế an toàn hơn và biết đo p95/p99.

## 2. Các thuật ngữ cần hiểu chính xác

### 2.1. Atomicity của một lệnh không bằng toàn bộ nghiệp vụ nguyên tử

Trong mô hình thực thi Redis điển hình, một lệnh được xử lý đến khi hoàn tất mà không có lệnh từ client khác xen vào giữa các bước của **chính lệnh đó**. Ví dụ hai client cùng gọi `INCR counter` sẽ làm giá trị tăng hai lần khi cả hai lệnh thực thi thành công, thay vì cả hai cùng đọc số cũ rồi ghi đè.

Nhưng nếu một thao tác nghiệp vụ gồm:

~~~text
GET counter
Tính toán ở Java
SET counter newValue
~~~

thì **ba bước** không được bảo đảm nguyên tử, dù từng lệnh `GET` hoặc `SET` là một lệnh Redis riêng được xử lý nguyên tử.

### 2.2. Isolation: kết quả có thể quan sát giữa các lệnh nào?

- Với **một lệnh Redis**: không có cửa sổ để lệnh client khác xen vào giữa nội bộ lệnh.
- Với **pipeline các lệnh thường**: lệnh phía client khác **có thể** được thực thi xen giữa những lệnh trong luồng công việc; pipeline không cam kết nhóm lệnh có isolation.
- Với **`MULTI ... EXEC`**: Redis thực thi các lệnh đã xếp hàng trong giao dịch như một chuỗi không bị lệnh từ client khác xen vào trong lúc `EXEC`.
- Với **Lua/Function**: server xử lý logic trong một script/function một cách nguyên tử đối với các lệnh từ client khác, trong giới hạn mô hình thực thi và các API được phép.

Isolation ở đây **không** đồng nghĩa transaction Redis giống mọi hệ quản trị quan hệ có rollback và nhiều mức isolation.

### 2.3. Durability, replication và acknowledgement là chuyện riêng

Redis có RDB, AOF, replication và failover. Một `EXEC` hoặc `EVAL` thành công không tự chứng minh thay đổi đã được ghi bền vững trên disk hoặc được replica xác nhận theo SLA doanh nghiệp.

Nếu ứng dụng cần mức độ bền/nhất quán cao, phải cấu hình persistence, replication, backup và các cơ chế chờ xác nhận phù hợp; không gắn nhãn `MULTI/EXEC` là “ACID đầy đủ” theo nghĩa tương đương database có giao dịch bền vững.

### 2.4. Consistency của nghiệp vụ phải được thiết kế

Nếu invariant là:

~~~text
remaining >= 0
và user không thể đăng ký hai lần
và remaining + cardinality(enrolled) = capacity
~~~

thì Redis **không tự biết** invariant ấy. Một transaction chứa `DECR` rồi `SADD` vẫn có thể cập nhật sai nếu ứng dụng chưa kiểm tra duplicate user hoặc còn chỗ. Phải chọn đúng điều kiện và đảm bảo cùng một thao tác có thể duy trì invariant.

## 3. Bảng so sánh bốn cơ chế

| Tiêu chí | Lệnh đơn | Pipeline | MULTI/EXEC | Lua script / Redis Function |
|---|---|---|---|---|
| Mục tiêu chính | Thao tác nguyên tử có sẵn | Giảm round trip | Thực thi nhóm lệnh liên tiếp | Logic điều kiện phía Redis |
| Đơn vị thực thi | Một lệnh | Nhiều lệnh riêng | Các lệnh đã queue, chạy lúc `EXEC` | Một đoạn logic server-side |
| Có isolation cho **cả nhóm**? | Không có nhóm | **Không** | **Có**, trong pha thực thi EXEC | **Có**, trong pha script/function |
| Có thể đọc kết quả trung gian để rẽ nhánh trên server? | Theo khả năng chính lệnh | Không; client thường nhận phản hồi sau | Không trực tiếp bằng logic `if` của client bên trong MULTI | **Có**, có `if` / kiểm tra / vòng lặp có giới hạn |
| Rollback các write trước nếu lệnh sau lỗi runtime? | Không áp dụng | **Không** | **Không** | **Không** |
| Giảm round trip nhiều lệnh? | Một lần/lệnh | **Có** | Không mặc nhiên nếu client chờ QUEUED từng lệnh; có thể pipeline | **Có**, thường một request EVAL/FCALL |
| Hỗ trợ retry an toàn tự động? | Phụ thuộc lệnh/idempotency | Không mặc định | Không mặc định; WATCH có thể retry khi tranh chấp | Không mặc định; phải thiết kế idempotency |
| Độ phức tạp | Thấp | Thấp–trung bình | Trung bình | Trung bình–cao |
| Điểm cần cảnh giác | Đừng tách primitive nguyên tử | Không có transaction | WATCH abort, runtime error không rollback | Chặn server nếu chạy lâu; lỗi không rollback |

**Ghi nhớ ngắn:** pipeline là **tối ưu đường truyền**, transaction là **nhóm lệnh cách ly**, Lua/Function là **logic có điều kiện đặt sát dữ liệu**, còn lệnh đơn là lựa chọn đầu tiên khi primitive Redis đã giải quyết trọn yêu cầu.

## 4. Lệnh đơn: ưu tiên primitive nguyên tử sẵn có

### 4.1. Lỗi read-modify-write và cách thay bằng INCR

Ví dụ không an toàn:

~~~java
String old = jedis.get("app:lab:views");
long next = Long.parseLong(old) + 1L;
jedis.set("app:lab:views", Long.toString(next));
~~~

Hai request có thể đều đọc 100 rồi cùng ghi 101. Kết quả cuối là 101 thay vì 102: đây là **lost update**.

Dùng lệnh đơn:

~~~redis
SET app:lab:views 100
INCR app:lab:views
INCR app:lab:views
GET app:lab:views
~~~

Nếu hai lệnh `INCR` thành công, kết quả cuối là **102**. Redis xử lý mỗi `INCR` nguyên tử; không cần `WATCH`, `MULTI` hay Lua chỉ để tăng một counter String.

Các primitive khác cũng đáng cân nhắc:

| Nhu cầu | Lệnh lõi phù hợp | Ý nghĩa |
|---|---|---|
| Giảm 1 | `DECR key` | Tăng/giảm counter nguyên tử theo một lệnh |
| Tăng N | `INCRBY key N` | Tránh GET–SET |
| Thêm member duy nhất | `SADD set member` | Không tạo trùng member |
| Tăng score | `ZINCRBY zset n member` | Cập nhật score nguyên tử |
| Đánh dấu bit và biết giá trị cũ | `SETBIT key offset 1` | Một lệnh trả bit trước đó |
| Tạo key nếu chưa có, cùng TTL | `SET key value NX EX seconds` | Điều kiện tồn tại và TTL trong một lệnh |
| Thao tác lấy và xóa String | `GETDEL key` khi được hỗ trợ | Tránh GET rồi DEL có cửa sổ tranh chấp |
| Đọc và đổi TTL | `GETEX key ...` khi được hỗ trợ | Lấy giá trị kèm điều chỉnh expiration bằng một lệnh |

**Đúng nguyên tử không đồng nghĩa được phép retry vô hạn.** Ví dụ client timeout sau `INCR` nhưng Redis đã tăng; retry `INCR` có thể tăng thêm một lần nữa. Nếu event phải tăng **đúng một lần**, cần idempotency key/transaction nghiệp vụ thích hợp.

### 4.2. SET NX EX: giảm số lệnh và tránh key không TTL

~~~redis
SET app:lab:lease:job42 worker-a NX EX 30
~~~

Lệnh trả `OK` nếu key chưa tồn tại và được tạo; trường hợp tồn tại thường trả nil. TTL 30 giây được đặt **cùng trong lệnh**, tránh cửa sổ khi làm hai lệnh `SETNX` rồi `EXPIRE` mà client có thể chết giữa chừng.

Đây có thể là một phần của mô hình lease, nhưng **không tự tạo distributed lock hoàn chỉnh** với gia hạn, xử lý clock/GC pause, fencing token, crash hoặc failover. Khi xóa lease, phải kiểm tra **owner token**, không `DEL` một key có thể đã được worker khác giành lại.

### 4.3. Lệnh đơn đã bao gồm logic mà code Java định làm

Ví dụ:

~~~text
Sai: GET currentScore → currentScore+5 → ZADD score mới
Tốt hơn: ZINCRBY leaderboard 5 user42

Sai: SISMEMBER group user42 → nếu chưa thì SADD group user42
Tốt hơn: SADD group user42; xem kết quả thêm mới
~~~

Một primitive nguyên tử vừa đơn giản, vừa giảm round trip và giảm bề mặt race condition. Chỉ dùng transaction/script khi invariant cần phối hợp nhiều thao tác hoặc điều kiện mà lệnh sẵn có chưa biểu diễn được.

## 5. Pipeline: tối ưu mạng, không tự cấp tính nguyên tử

### 5.1. Chi phí round trip và batching

Khi ứng dụng phải lấy 100 key trên một kết nối mạng, gọi tuần tự:

~~~text
Gửi GET key1 → chờ reply
Gửi GET key2 → chờ reply
...
Gửi GET key100 → chờ reply
~~~

có thể chịu chi phí round trip nhiều lần. Pipeline cho phép **gửi các lệnh nối tiếp mà chưa chờ từng phản hồi**, rồi đọc kết quả theo thứ tự tương ứng.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant R as Redis
    Note over J,R: Không dùng pipeline
    J->>R: GET k1
    R-->>J: v1
    J->>R: GET k2
    R-->>J: v2
    Note over J,R: Có pipeline
    J->>R: GET k1
    J->>R: GET k2
    R-->>J: v1
    R-->>J: v2
~~~

Pipeline là **cách giao tiếp/đệm lệnh ở client và protocol**, không phải một lệnh Redis tên `PIPELINE`. Server vẫn xử lý các lệnh riêng và trả phản hồi riêng. Do đó:

- Pipeline **không** bảo đảm cả batch thành công hoặc thất bại cùng nhau.
- Pipeline **không** tạo snapshot cho nhiều lệnh đọc.
- Pipeline **không** bảo đảm những lệnh của client khác không được chạy xen giữa cả workflow.
- Pipeline **không** cho phép client biết kết quả một lệnh chưa nhận phản hồi để quyết định lệnh kế tiếp trong cùng đợt đã gửi.
- Pipeline **không** giải quyết mất kết nối giữa lúc gửi batch và nhận reply.

### 5.2. Ví dụ dùng pipeline hợp lý

Dùng để đẩy các sự kiện độc lập:

~~~text
INCR app:lab:stats:pageA
INCR app:lab:stats:pageB
INCR app:lab:stats:pageC
~~~

Ba `INCR` đều là lệnh đơn nguyên tử, nên pipeline giúp giảm chờ mạng. Nhưng nếu một lệnh sai kiểu dữ liệu, những lệnh khác **không tự rollback**.

Với multi-key read:

~~~text
GET profile:u1
GET profile:u2
GET profile:u3
~~~

pipeline phù hợp để gom các thao tác độc lập, nhưng profile `u1` và `u3` có thể được quan sát tại **hai thời điểm khác nhau**, không phải snapshot nhất quán.

### 5.3. Pipeline không giải quyết read-check-write

Sai:

~~~text
Pipeline:
  GET remaining
  DECR remaining
  SADD enrolled user42
~~~

Vấn đề là `DECR` đã được gửi trước khi client biết kết quả `GET`; pipeline không thể làm `if remaining > 0` một cách an toàn. Gửi cả ba lệnh **không bảo đảm không âm**, thậm chí một client có thể làm giảm số chỗ khi không còn chỗ.

Nếu ứng dụng cần điều kiện dựa vào giá trị hiện tại, dùng `WATCH` + retry hoặc script/function phía server.

### 5.4. Batch size và chi phí bộ nhớ

Redis phải giữ phản hồi chưa được client đọc, nên pipeline cực lớn có thể dùng RAM server/client và tăng latency. Chia thành những batch có kích thước vừa phải theo kết quả đo (ví dụ vài trăm đến vài nghìn lệnh tùy payload/QPS), không gửi vô hạn lệnh rồi mới đọc reply.

Đo p95/p99, bytes truyền, throughput, số connection và backpressure. Pipeline hiệu quả phụ thuộc RTT, kích thước response và tài nguyên server; không có một batch size đúng cho mọi hệ thống.

### 5.5. Pipeline kết hợp được với transaction

Có thể gửi `MULTI`, các lệnh, `EXEC` qua pipeline để tránh chờ từng phản hồi `QUEUED`. **Tính cách ly** vẫn đến từ `MULTI/EXEC`, **không đến từ pipeline**. Thứ tự phản hồi phải được parse đúng: `OK` cho MULTI, `QUEUED` cho từng lệnh, và danh sách kết quả khi EXEC.

## 6. MULTI và EXEC: nhóm lệnh cách ly

### 6.1. Cú pháp cơ bản

~~~redis
MULTI
INCR app:lab:tx:counter
INCR app:lab:tx:counter
GET app:lab:tx:counter
EXEC
~~~

Trong transaction:

1. `MULTI` bắt đầu chế độ xếp hàng lệnh trên kết nối hiện tại.
2. Các lệnh dữ liệu hợp lệ nhận phản hồi `QUEUED`; **chưa được thực thi ngay**.
3. `EXEC` thực thi các lệnh đã xếp hàng theo thứ tự, không xen lệnh từ client khác vào giữa.
4. Phản hồi của `EXEC` là danh sách kết quả tương ứng từng lệnh đã queue.

Ví dụ xác định dữ liệu từ đầu:

~~~redis
SET app:lab:tx:counter 0
MULTI
INCR app:lab:tx:counter
INCR app:lab:tx:counter
GET app:lab:tx:counter
EXEC
~~~

Kết quả phần `EXEC` tương ứng:

~~~text
1) (integer) 1
2) (integer) 2
3) "2"
~~~

Các giá trị `INCR` và `GET` cùng transaction thấy hiệu ứng của những lệnh trước trong danh sách.

### 6.2. Transaction không có logic IF trên kết quả QUEUED ở Java

Nếu ứng dụng Java gọi `GET` trong `MULTI`, nó thường nhận một đối tượng kết quả được queue, **không có giá trị thực** để lập tức tính quyết định như:

~~~text
MULTI
current = GET remaining
if current > 0:
    DECR remaining
EXEC
~~~

Đó không phải cú pháp Redis transaction có thể thực hiện trực tiếp. Lệnh `GET` chỉ chạy khi `EXEC`, nên kết quả không thể được dùng bởi một nhánh `if` ở phía client **trong cùng transaction chưa EXEC**.

Có hai cách chính để giải quyết điều kiện:

- Đọc trước và bảo vệ optimistic concurrency bằng `WATCH`, sau đó `MULTI/EXEC`, retry khi xung đột.
- Dùng Lua/Function phía server để đọc và rẽ nhánh trong một lần thực thi.

### 6.3. DISCARD và UNWATCH

~~~redis
MULTI
INCR app:lab:tx:counter
DISCARD
~~~

`DISCARD` bỏ queue transaction chưa thực thi; giá trị counter không bị tăng bởi lệnh đã queue. Tuy nhiên, **DISCARD không thể hoàn tác một EXEC đã thực hiện**.

`UNWATCH` bỏ trạng thái giám sát key của `WATCH` trên kết nối nếu muốn kết thúc việc theo dõi mà không EXEC. Khi kết nối được dùng lại trong pool, phải bảo đảm trạng thái WATCH/transaction đã được kết thúc đúng cách.

## 7. Transaction Redis KHÔNG tự rollback lỗi runtime

Đây là khác biệt quan trọng với nhiều hệ cơ sở dữ liệu quan hệ.

### 7.1. Lỗi khi xếp hàng vs lỗi khi thực thi

Một transaction có thể gặp:

- **Lỗi lúc queue**: cú pháp/số tham số sai hoặc một loại lỗi trước EXEC. Redis đánh dấu transaction có lỗi; `EXEC` sẽ báo kiểu `EXECABORT` và các lệnh đã queue không được chạy trong tình huống đó.
- **Lỗi runtime khi EXEC**: ví dụ `INCR` trên String không chứa số. Những lệnh khác trong cùng EXEC **vẫn có thể được thực thi**, và write trước đó **không bị rollback**.

Ví dụ nên chạy trong lab:

~~~redis
SET app:lab:tx:not-number hello
DEL app:lab:tx:other
MULTI
SET app:lab:tx:other completed
INCR app:lab:tx:not-number
GET app:lab:tx:other
EXEC
~~~

Trong kết quả của `EXEC`:

- `SET app:lab:tx:other completed` thành công.
- `INCR app:lab:tx:not-number` báo lỗi vì giá trị không phải số nguyên.
- `GET app:lab:tx:other` vẫn có thể trả `completed`.

Đây không phải transaction “tất cả rollback khi bất kỳ lệnh nào lỗi”. Redis bảo đảm **không có client khác xen lệnh vào chuỗi thực thi `EXEC`**, nhưng **không có undo log/rollback cho lỗi runtime**.

### 7.2. Hậu quả cho thiết kế nghiệp vụ

Không giả định:

~~~text
MULTI
DECR remaining
SADD enrolled userId
EXEC
~~~

là một phép đăng ký an toàn trong mọi tình huống. Transaction chạy cả hai lệnh không có điều kiện đủ chỗ hoặc chống duplicate, và nếu một lệnh lỗi runtime thì lệnh còn lại vẫn có thể ghi dữ liệu.

Trước khi dùng transaction nhiều key, phải kiểm soát kiểu dữ liệu, precondition và invariant. Với thao tác phức tạp, cần kiểm tra điều kiện **trước khi ghi** trong Lua/Function hoặc có chiến lược bù/khôi phục khi lỗi.


## 8. WATCH: optimistic locking khi nhiều client cùng tranh chấp

`WATCH` cho phép client yêu cầu Redis theo dõi thay đổi trên một hoặc nhiều key **trước** khi bắt đầu `MULTI`. Nếu một key được theo dõi đã bị thay đổi trước thời điểm `EXEC`, Redis **hủy việc thực thi transaction**: `EXEC` trả nil/null thay vì danh sách kết quả.

### 8.1. Quy trình cơ bản

~~~text
WATCH key
current = GET key
Tính quyết định bằng current ở client
MULTI
  các lệnh ghi
EXEC
Nếu EXEC == nil:
    có tranh chấp, đọc lại và thử lại có giới hạn
Nếu EXEC có danh sách kết quả:
    kiểm tra kết quả từng lệnh
~~~

Mọi thao tác `WATCH`, `GET`, `MULTI` và `EXEC` cho một transaction phải được thực hiện trên **cùng một connection Redis**, vì trạng thái giám sát là trạng thái của connection. Không lấy connection A để WATCH rồi dùng connection B để EXEC.

`WATCH` **không khóa key để các client khác ngừng ghi**. Nó là cơ chế **optimistic concurrency control**: client khác vẫn ghi bình thường; nếu thay đổi xảy ra, transaction đang định commit sẽ tự bị hủy.

### 8.2. Thí nghiệm với hai kết nối

Chuẩn bị tại client A:

~~~redis
SET app:lab:watch:balance 100
WATCH app:lab:watch:balance
GET app:lab:watch:balance
~~~

Client A đọc thấy 100. Trước khi A gọi `EXEC`, ở **client B** chạy:

~~~redis
SET app:lab:watch:balance 120
~~~

Trở lại client A:

~~~redis
MULTI
SET app:lab:watch:balance 90
EXEC
~~~

`EXEC` trả **nil/null** vì key được WATCH đã thay đổi. Giá trị 90 **không được ghi** bởi transaction của A. Khi đọc lại key, kết quả là 120 (nếu không có write khác).

Nếu client B **không** can thiệp, thao tác `EXEC` có thể thành công; nhưng một transaction thành công chỉ bảo đảm không có thay đổi bị WATCH phát hiện trong cửa sổ đó, không chứng minh các invariant nghiệp vụ khác đúng.

### 8.3. WATCH và key hết hạn

Sự thay đổi khiến WATCH abort có thể đến từ ghi/xóa, **hết TTL** hoặc eviction. Với Redis hiện đại (từ Redis 6.0.9), key hết hạn giữa `WATCH` và `EXEC` cũng có thể làm transaction bị hủy. Một chương trình không thể dựa vào giả định “không có client ghi nên WATCH luôn commit”.

Điểm cần lưu ý:

- WATCH **trước MULTI**, không đặt WATCH như một lệnh cần queue trong MULTI.
- Có thể WATCH nhiều key, nhưng số key nhiều làm tăng khả năng abort/retry.
- Sau `EXEC` hoặc `UNWATCH`, trạng thái WATCH được giải phóng theo cơ chế Redis.
- Nếu client quyết định không giao dịch (ví dụ hết chỗ), gọi `UNWATCH` hoặc kết thúc connection đã được quản lý đúng.
- Khi `EXEC` trả nil, **không coi là transaction đã thành công**; retry cần đọc trạng thái mới.
- Tránh vòng retry vô hạn khi contention cao; thêm backoff/jitter và giới hạn số lần thử.

### 8.4. WATCH chưa giải quyết mọi tình huống

Giả sử chỉ WATCH `remaining` nhưng vẫn dùng `SADD enrolled user42`. Nếu user42 đã ở Set, `SADD` trả 0; nếu code vẫn giảm remaining, số chỗ bị mất. Điều kiện “user chưa đăng ký” cũng phải được kiểm tra, và nếu cần nhất quán phải WATCH những key có thể làm thay đổi quyết định, hoặc chuyển sang script phía server.

Nếu giao dịch liên quan nhiều key ở Redis Cluster, các key phải thỏa điều kiện cùng hash slot tương ứng. Không dùng WATCH như một phép transaction phân tán xuyên shard.

## 9. Lua EVAL: đưa kiểm tra và cập nhật vào một lần thực thi

Khi điều kiện phải được xác minh **ngay cạnh write**, Lua là một lựa chọn hữu ích. Redis cung cấp các lệnh như `EVAL` và `EVALSHA` trên các phiên bản hỗ trợ scripting. Lua script có thể:

1. Đọc số chỗ còn lại.
2. Kiểm tra user đã đăng ký hay chưa.
3. Từ chối nếu hết chỗ.
4. Giảm số chỗ và thêm user **trong cùng một lượt thực thi**.

### 9.1. Ví dụ đăng ký lớp học với script

Dữ liệu:

~~~text
KEYS[1] = app:lab:class:{redis101}:remaining  (String integer)
KEYS[2] = app:lab:class:{redis101}:enrolled   (Redis Set)
ARGV[1] = userId cần đăng ký
~~~

Script:

~~~lua
-- KEYS[1]: remaining
-- KEYS[2]: enrolled
-- ARGV[1]: stable user ID
local remainingKey = KEYS[1]
local enrolledKey = KEYS[2]
local userId = ARGV[1]

-- Đọc kiểu trước khi ghi để tránh partial side effect do WRONGTYPE.
local balanceType = redis.call('TYPE', remainingKey).ok
local setType = redis.call('TYPE', enrolledKey).ok

if balanceType ~= 'string' then
  return redis.error_reply('remaining must be existing String')
end

if setType ~= 'none' and setType ~= 'set' then
  return redis.error_reply('enrolled must be Set or absent')
end

local remaining = tonumber(redis.call('GET', remainingKey))
if not remaining or remaining < 0 or remaining % 1 ~= 0 then
  return redis.error_reply('invalid remaining count')
end

if redis.call('SISMEMBER', enrolledKey, userId) == 1 then
  return {0, remaining}  -- already enrolled, no write
end

if remaining <= 0 then
  return {1, remaining}  -- sold out, no write
end

redis.call('DECR', remainingKey)
redis.call('SADD', enrolledKey, userId)
return {2, remaining - 1} -- enrolled successfully
~~~

Quy ước kết quả:

| Mã | Nghĩa | Có cập nhật không? |
|---:|---|---|
| 0 | User đã đăng ký | Không |
| 1 | Không còn chỗ | Không |
| 2 | Đăng ký thành công | Giảm remaining và thêm member |

Trong phạm vi Redis thực thi script, lệnh client khác không xen vào **giữa các bước** của script. Hai request cùng đăng ký khi `remaining=1`, nếu user khác nhau, sẽ có một request thành công và request còn lại gặp `sold out`.

**Tiền đề dữ liệu:** key `remaining` phải được khởi tạo hợp lệ, số chỗ và Set đã đồng bộ trước khi chạy script. Script này không tự biết `capacity` hoặc lịch sử sửa trạng thái ở hệ thống bên ngoài.

### 9.2. Gọi EVAL trong redis-cli

Với script ngắn và một key, có thể thử trực tiếp:

~~~redis
SET app:lab:lua:counter 0
EVAL "return redis.call('INCR', KEYS[1])" 1 app:lab:lua:counter
GET app:lab:lua:counter
~~~

Ở đây:

- Phần đầu là nội dung Lua code.
- `1` là số lượng key được khai báo.
- `app:lab:lua:counter` được truyền qua `KEYS[1]`.

Đối với script đăng ký nhiều dòng ở phần 9.1, nên lưu script trong **mã ứng dụng hoặc cấu hình triển khai đã được quản trị**, rồi gọi `EVAL` thông qua thư viện Java; không cần ép một đoạn Lua dài thành chuỗi redis-cli khó đọc.

### 9.3. KEYS và ARGV: tại sao phải khai báo rõ?

Redis yêu cầu script khai báo những **key được truy cập** qua danh sách key chính thức của lệnh. Đối với `EVAL`, đó là `numkeys` và các đối số vào `KEYS`; tham số không phải key đi qua `ARGV`.

Không tạo key động bằng nối chuỗi tùy tiện bên trong Lua rồi truy cập mà không khai báo trong KEYS, nhất là trong Redis Cluster. Việc khai báo key giúp Redis định tuyến, kiểm tra quyền và áp các ràng buộc về hash slot thích hợp.

`ARGV` là dữ liệu đầu vào không được tin cậy. Validate ID, số nguyên, độ dài chuỗi, quyền truy cập và tên key ở tầng ứng dụng, đồng thời kiểm tra tiền đề tại server khi cần.

### 9.4. Lua atomic nhưng không có rollback khi lỗi sau write

Một script đang chạy có thể đã thực hiện `SET` rồi gặp lỗi `WRONGTYPE` ở lệnh sau. Redis **không tự hoàn tác** write đã thực hiện.

Ví dụ nguy hiểm:

~~~lua
redis.call('SET', KEYS[1], 'done')
redis.call('INCR', KEYS[2]) -- sẽ lỗi nếu key2 chứa "hello"
return 'ok'
~~~

Nếu `INCR` lỗi, key1 đã được đổi thành `done`. Đó là lý do script ở phần 9.1 **kiểm tra kiểu và điều kiện trước khi ghi**.

Đừng hiểu “script nguyên tử” như “mọi write rollback khi lỗi”. Atomicity trong ví dụ nói về **không có lệnh khác xen vào lúc thực thi**, không phải một undo log.

### 9.5. Script chạy lâu có thể chặn các client khác

Redis Lua script chạy trong mô hình thực thi bảo đảm isolation với các lệnh Redis khác; một script CPU-bound hoặc vòng lặp trên hàng triệu member có thể giữ server bận và làm tăng p95/p99 latency của mọi request liên quan.

Nguyên tắc:

- Viết script **ngắn**, thời gian thực thi bị chặn bởi giới hạn rõ ràng.
- Không quét toàn bộ keyspace hoặc duyệt một Set lớn trong một script lâu.
- Không có I/O mạng tùy ý hoặc thao tác ngoài Redis kiểu giao dịch xuyên hệ thống.
- Sử dụng `SLOWLOG`, latency metrics, giới hạn input và code review.
- Khi script đã ghi dữ liệu, không giả định luôn có thể hủy an toàn bằng `SCRIPT KILL`.

Script chỉ nên xử lý phần invariant cần nguyên tử; những tác vụ dài như gửi email, gọi HTTP hoặc xây báo cáo nên ở service/queue riêng.

### 9.6. EVALSHA và cache script

`EVALSHA` gọi script đã được server nhận biết theo SHA1 của nội dung, giúp tránh gửi lại toàn bộ code mỗi lần. Tuy nhiên, script cache có thể bị mất sau restart/failover hoặc bị flush/evict theo chính sách phiên bản; client phải xử lý lỗi `NOSCRIPT` và tải lại script hoặc dùng cơ chế script loading tương thích.

Không coi `EVALSHA` là một deployment artifact bền vững trên mọi node. Với Redis Cluster, script có thể cần được tải/khả dụng trên node thực thi. Các phiên bản Redis mới còn có Redis Functions để triển khai logic bền vững hơn như một thư viện được quản trị.

## 10. Redis Functions: logic server-side được triển khai thành thư viện

Redis 7 bổ sung **Redis Functions** với các lệnh như `FUNCTION LOAD`, `FUNCTION LIST` và `FCALL`. Chúng giúp quản lý logic phía server như một tài sản triển khai, thay vì phụ thuộc duy nhất vào script cache.

Khái niệm:

~~~text
Deployment:
  FUNCTION LOAD <function-library-code>

Ứng dụng:
  FCALL register_user 2 remainingKey enrolledKey userId
~~~

Đây là **mã giả minh họa**, không phải thư viện Function có thể chạy ngay. Thư viện Function phải tuân thủ cú pháp engine và khai báo function đúng; muốn tạo hoặc cập nhật thư viện cần quyền cùng quy trình deployment.

Một thư viện Lua function tối giản để tăng counter:

~~~lua
#!lua name=lab_counters

redis.register_function('inc_one', function(keys, args)
  if #keys ~= 1 then
    return redis.error_reply('one key required')
  end
  return redis.call('INCR', keys[1])
end)
~~~

Sau khi thư viện đã được nạp bằng quy trình `FUNCTION LOAD` phù hợp:

~~~redis
SET app:lab:function:counter 0
FCALL inc_one 1 app:lab:function:counter
GET app:lab:function:counter
~~~

Cấu trúc và quyền triển khai Redis Function thay đổi theo phiên bản/bản phân phối. Function có các thuộc tính atomically executed về tương tác với lệnh khác giống hướng server-side scripting; **không có automatic rollback** cho các write đã thực hiện trước lỗi.

### 10.1. EVAL hay FCALL?

| Tiêu chí | `EVAL`/`EVALSHA` | `FCALL` / Redis Functions |
|---|---|---|
| Mã logic | Script do client gửi hoặc dùng từ cache | Function trong thư viện được triển khai ở Redis |
| Vòng đời | Script cache cần xử lý `NOSCRIPT`/load | Thư viện được quản lý bằng lệnh FUNCTION và cơ chế persistence tương ứng |
| Cách gọi | `EVAL` code hoặc `EVALSHA` digest | `FCALL` function-name |
| Điều kiện chạy | Server hỗ trợ scripting, quyền ACL | Redis 7+ hoặc bản tương thích có Functions, quyền ACL |
| Khả năng đọc/ghi có điều kiện | Có | Có |
| Giới hạn quan trọng | Atomic execution, **không rollback**, không viết script chậm | Tương tự, cần deployment/versioning |

**Không gửi `FUNCTION LOAD` trên production khi không có quyền/phê duyệt**; đây là thay đổi logic server, khác với chỉ gọi một hàm đã triển khai. Cần code review, version, canary và rollback chức năng.

## 11. So sánh theo tình huống nghiệp vụ

| Yêu cầu | Cơ chế nên xem trước | Vì sao |
|---|---|---|
| Tăng một counter nhận request | `INCR` | Primitive nguyên tử, một round trip |
| Đặt TTL nếu key chưa có | `SET NX EX` | Một lệnh xử lý điều kiện và expiration |
| Đọc điểm của 500 user thuộc các key độc lập | Pipeline / batch | Giảm round trip, không yêu cầu transaction |
| Cập nhật hai key mà không lộ trạng thái trung gian giữa các lệnh Redis | `MULTI/EXEC` | Group execution không xen lệnh khác |
| Đọc trước rồi cập nhật nếu version không đổi | `WATCH` + `MULTI/EXEC` | Optimistic CAS có retry |
| Kiểm tra còn chỗ, chống duplicate và trừ chỗ | Lua/Function | Đọc–rẽ nhánh–ghi trong một lần server-side |
| Đếm ID duy nhất theo Set | `SADD`/`SCARD` | Không tự tạo duplicate |
| Update nhiều field của cùng Hash | `HSET key field value ...` | Một lệnh Hash nhiều field |
| Gửi email và ghi Redis cùng transaction | Không cơ chế Redis nào đủ một mình | Cần outbox/idempotency và nguồn giao dịch |
| Chuyển tiền giữa hai nguồn sự thật khác nhau | Không chỉ MULTI/Lua | Phải có transaction phù hợp và chính sách bền vững/đối soát |

### 11.1. Sơ đồ chọn cơ chế

~~~mermaid
flowchart TD
    A["Cần thao tác gì trong Redis?"] --> B{"Một lệnh đã biểu diễn invariant?"}
    B -- "Có" --> C["Ưu tiên lệnh đơn: INCR, SADD, SET NX EX..."]
    B -- "Không" --> D{"Chỉ muốn giảm round trip?"}
    D -- "Có" --> E["Pipeline/batch các lệnh độc lập"]
    D -- "Không" --> F{"Có thể cố định trước nhóm lệnh ghi?"}
    F -- "Có" --> G{"Cần read-check-write với tranh chấp?"}
    G -- "Không" --> H["MULTI/EXEC"]
    G -- "Có" --> I["WATCH + MULTI/EXEC + retry"]
    F -- "Không, phải rẽ nhánh theo dữ liệu mới" --> J["Lua EVAL hoặc Redis Function"]
    H --> K["Kiểm tra runtime errors và invariant"]
    I --> K
    J --> K
~~~

Sơ đồ là định hướng kỹ thuật, không thay thế đánh giá độ bền, cluster, quyền và yêu cầu nghiệp vụ ngoài Redis.

## 12. Redis Cluster: giới hạn hash slot và tính nguyên tử

Trên Redis Cluster, mỗi key thuộc một hash slot. Những thao tác nhiều key cần thực thi cùng lúc thường phải đặt key trong **cùng slot** để Redis có thể thực hiện transaction hoặc script theo mô hình hỗ trợ.

Ví dụ:

~~~text
app:lab:class:{redis101}:remaining
app:lab:class:{redis101}:enrolled
                ^------^
                 cùng hash tag
~~~

Hai key dùng chung hash tag `{redis101}` nên có cùng hash slot. Có thể kiểm tra trong môi trường Cluster:

~~~redis
CLUSTER KEYSLOT app:lab:class:{redis101}:remaining
CLUSTER KEYSLOT app:lab:class:{redis101}:enrolled
~~~

Cả hai phải cho cùng slot để dùng script thao tác đa key trên một node theo thiết kế trên.

Một số điểm cốt lõi:

- `MULTI/EXEC` không tự trở thành transaction phân tán cho các key ở nhiều shard.
- `EVAL`/`FCALL` đa key không thể coi là có atomicity xuyên những node/slot độc lập.
- `WATCH` với tập key phân tán nhiều slot không phải một cơ chế kiểm soát xung đột toàn cluster.
- Pipeline có thể gửi lệnh đến nhiều shard qua một client cluster, nhưng vẫn **không tạo transaction phân tán**.
- Redis client phải hỗ trợ Cluster, route lệnh tới đúng node và xử lý `MOVED`/`ASK` theo topology.

Không đặt **mọi** key toàn hệ thống dưới cùng một hash tag chỉ để tránh `CROSSSLOT`; việc đó gây hotspot và làm giảm khả năng phân tán tải. Chọn aggregate boundary thật sự cần atomicity, ví dụ một lớp học, một đơn hàng hoặc một tài khoản.

### 12.1. Chuyển giữa hai tài khoản trên hai slot

Giả sử tài khoản A và B ở hai slot khác nhau. Một Lua script chạy trên một node không thể tự bảo đảm debit A và credit B theo một transaction nguyên tử xuyên shard.

Phải chọn một trong những mô hình phù hợp:

- Gom dữ liệu buộc phải atomic vào cùng slot nếu quy mô và phân bố tải cho phép.
- Dùng nguồn giao dịch có khả năng transaction phù hợp làm hệ thống có thẩm quyền.
- Thiết kế workflow nhiều bước có idempotency, compensating actions, reconciliation và trạng thái trung gian được phép.
- Không quảng bá pipeline hay MULTI trên từng shard riêng là một transaction xuyên shard.

## 13. TTL, lỗi mạng và retry trong những thao tác đồng thời

### 13.1. TTL có thể làm thay đổi kết quả WATCH

Key được WATCH có thể hết hạn trước `EXEC`. Với Redis hiện đại, expiration được coi là thay đổi có thể làm abort transaction. Thiết kế retry phải xử lý cả khả năng không còn key sau khi đọc lại; không tự dùng số đếm mặc định 0 trong nghiệp vụ nếu key thiếu có nghĩa là “chưa khởi tạo”.

### 13.2. Mất phản hồi không có nghĩa thao tác chưa thực thi

Dòng thời gian:

~~~text
Client gửi EVAL hoặc EXEC
Redis thực thi và cập nhật key
Kết nối mạng bị ngắt
Client không nhận được phản hồi
~~~

Client có thể không biết thao tác đã được commit hay chưa. Retry mù quáng `INCR`, `DECR` hoặc script trừ số chỗ **có thể thực hiện lại tác động**, trừ khi thao tác được thiết kế idempotent theo một request/event ID.

Các phương án:

- Đính kèm **requestId** và lưu trạng thái đã xử lý trong cùng phạm vi atomicity.
- Đọc/check trạng thái thực tế với điều kiện rõ ràng trước retry.
- Với message broker/database, dùng inbox/outbox và unique constraint để chống trùng ở nguồn có thẩm quyền.
- Xác định TTL cho idempotency record đủ bao phủ cửa sổ retry.
- Đừng gắn `EXEC=success` với điều kiện “đã bền vững trên tất cả replica”.

### 13.3. Durability và replication

Các lệnh như `WAIT` hỗ trợ chờ một mức xác nhận replication; khả năng chờ fsync theo AOF có thể phụ thuộc phiên bản/cấu hình, ví dụ `WAITAOF` trong các phiên bản có hỗ trợ. Tuy vậy, xác nhận từ replica **không tự tạo một giao dịch bền vững tuyệt đối trong mọi kiểu crash/failover**.

Phải xác định RPO/RTO, persistence policy, replication topology, snapshot/backup và cơ chế đối soát. Với dữ liệu thanh toán, kiểm toán hoặc số chỗ tuyệt đối quan trọng, cân nhắc nguồn dữ liệu giao dịch phù hợp thay vì chỉ tin vào một Redis script.


## 14. Java/Jedis: chọn API phù hợp với mục tiêu

Các ví dụ sử dụng Redis học tập tại `127.0.0.1:6379`. Với production, dùng kết nối pool, timeout, ACL/TLS, xử lý exception và client hỗ trợ Redis Cluster khi cần. Tên class/method có thể khác giữa các phiên bản Jedis; cần đối chiếu API thực tế của dependency đang sử dụng.

### 14.1. Lệnh đơn: tăng counter

~~~java
import redis.clients.jedis.Jedis;

public class AtomicCounterDemo {
    public static void main(String[] args) {
        String key = "app:lab:java:atomic-counter";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, "0");

            long first = jedis.incr(key);
            long second = jedis.incr(key);

            System.out.println(first);  // 1
            System.out.println(second); // 2

            jedis.del(key);
        }
    }
}
~~~

Dùng `INCR` để tránh race `GET→SET`. Tuy nhiên, nếu client không nhận được phản hồi của `INCR` do timeout, không tự retry nếu business event phải chính xác một lần.

### 14.2. Pipeline: hai lệnh độc lập

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Pipeline;
import redis.clients.jedis.Response;

public class PipelineDemo {
    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            String keyA = "app:lab:java:pipeline:a";
            String keyB = "app:lab:java:pipeline:b";

            jedis.set(keyA, "0");
            jedis.set(keyB, "hello");

            Pipeline pipeline = jedis.pipelined();
            Response<Long> count = pipeline.incr(keyA);
            Response<String> value = pipeline.get(keyB);

            pipeline.sync(); // gửi/nhận các lệnh và phản hồi đã queue

            System.out.println(count.get()); // 1
            System.out.println(value.get()); // "hello"

            jedis.del(keyA, keyB);
        }
    }
}
~~~

Trước `sync()`, các `Response<T>` là **kết quả chưa được resolve**; không dùng `get()` sớm để điều khiển logic phụ thuộc kết quả chưa nhận. Pipeline này không tạo transaction cho keyA/keyB.

### 14.3. MULTI/EXEC: nhóm lệnh không xen lệnh khác

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Transaction;

public class TransactionDemo {
    public static void main(String[] args) {
        String key = "app:lab:java:tx-counter";

        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(key, "0");

            Transaction tx = jedis.multi();
            tx.incr(key);
            tx.incr(key);
            tx.get(key);

            List<Object> results = tx.exec();

            System.out.println(results); // logic: [1, 2, "2"]
            jedis.del(key);
        }
    }
}
~~~

`exec()` trả kết quả theo thứ tự lệnh; từng phần tử có thể là lỗi thực thi. Dù `EXEC` được trả thành công ở mức protocol, cần kiểm tra lỗi **ở từng lệnh** trước khi báo nghiệp vụ hoàn tất.

### 14.4. WATCH: đăng ký có giới hạn và chống duplicate

Đoạn dưới minh họa optimistic transaction với **hai key cùng slot nếu dùng Redis Cluster**. Giả sử key remaining đã được khởi tạo là một số nguyên không âm, và key enrolled là Set hoặc chưa tồn tại.

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;
import redis.clients.jedis.Transaction;

public final class WatchEnrollmentDemo {
    private static final String REMAINING =
        "app:lab:class:{redis101}:remaining";
    private static final String ENROLLED =
        "app:lab:class:{redis101}:enrolled";

    public enum Outcome {
        ADDED, ALREADY_ENROLLED, SOLD_OUT, CONFLICT
    }

    public static Outcome enroll(Jedis jedis, String userId) {
        for (int attempt = 0; attempt < 5; attempt++) {
            jedis.watch(REMAINING, ENROLLED);

            String raw = jedis.get(REMAINING);
            if (raw == null) {
                jedis.unwatch();
                throw new IllegalStateException("Class not initialized");
            }

            long remaining = Long.parseLong(raw);
            if (jedis.sismember(ENROLLED, userId)) {
                jedis.unwatch();
                return Outcome.ALREADY_ENROLLED;
            }
            if (remaining <= 0) {
                jedis.unwatch();
                return Outcome.SOLD_OUT;
            }

            Transaction tx = jedis.multi();
            tx.decr(REMAINING);
            tx.sadd(ENROLLED, userId);
            List<Object> result = tx.exec();

            if (result == null) {
                // Có write/xóa/expire trên key WATCH: retry từ đầu.
                continue;
            }

            // Production: kiểm tra lỗi từng phần tử EXEC và invariant.
            return Outcome.ADDED;
        }

        return Outcome.CONFLICT;
    }
}
~~~

Mục đích đoạn mã là thể hiện **giao thức WATCH–đọc–kiểm tra–MULTI–EXEC**. Một triển khai production cần validate `userId`, kiểu dữ liệu, tính hợp lệ của remaining, lỗi runtime của `EXEC`, kết nối lỗi, retry policy và xử lý khi `Long.parseLong` báo exception.

Nếu xảy ra lỗi/exception giữa `WATCH` và `EXEC`, cần cleanup trạng thái WATCH trước khi reuse connection, hoặc đóng/discard connection đó. Không dùng chung một `Jedis` connection đồng thời giữa nhiều thread: transaction/WATCH là **trạng thái theo connection**.

### 14.5. Lua script: điều kiện phía server

Để gửi Lua từ Java, phương thức `eval` điển hình của Jedis nhận danh sách key và argument. Ví dụ script ngắn chỉ giảm nếu giá trị hiện tại lớn hơn 0:

~~~java
import java.util.List;
import redis.clients.jedis.Jedis;

public class ConditionalDecrementDemo {
    private static final String KEY = "app:lab:java:stock";

    private static final String LUA =
        "local raw = redis.call('GET', KEYS[1]); " +
        "if not raw then return -1 end; " +
        "local count = tonumber(raw); " +
        "if not count then return redis.error_reply('bad count') end; " +
        "if count <= 0 then return 0 end; " +
        "redis.call('DECR', KEYS[1]); " +
        "return 1";

    public static void main(String[] args) {
        try (Jedis jedis = new Jedis("127.0.0.1", 6379)) {
            jedis.set(KEY, "1");

            Object first = jedis.eval(LUA, List.of(KEY), List.of());
            Object second = jedis.eval(LUA, List.of(KEY), List.of());

            System.out.println(first);  // 1, đã giảm
            System.out.println(second); // 0, đã hết
            System.out.println(jedis.get(KEY)); // "0"

            jedis.del(KEY);
        }
    }
}
~~~

Trong ứng dụng thật, nếu có nhiều key hoặc yêu cầu idempotent theo `requestId`, hãy thiết kế script đầy đủ hơn với cùng hash slot và kiểm tra tiền đề **trước khi write**. Không viết script xử lý toàn bộ nghiệp vụ hệ thống, gửi HTTP hoặc vòng lặp không giới hạn trên Redis.

### 14.6. Transaction và pipeline không bị giới hạn phải chọn một

Một Java client có thể pipeline transaction commands để giảm round trip, nhưng vẫn phải parse phản hồi `QUEUED` và danh sách `EXEC` chính xác. **Việc bọc transaction trong pipeline không thay đổi tính chất của MULTI/EXEC**: không rollback lỗi runtime, không có branch server-side kiểu `if`.

## 15. Đo hiệu năng và các tiêu chí chọn cơ chế

### 15.1. Đo cùng một invariant, không chỉ đo một lệnh

Ví dụ benchmark đăng ký lớp học phải kiểm tra **tính đúng** sau khi chạy 1.000 request đồng thời:

~~~text
capacity = 100
successfulUniqueEnrollments = 100
remaining = 0
SCARD enrolled = 100
không user nào đăng ký hai lần
không có số âm hoặc write nửa chừng
~~~

Nếu một phương án có latency rất thấp nhưng làm `remaining=-5` thì đó là phương án **sai**, không thể gọi là tối ưu.

Đo trên dữ liệu thử, không tự gây tải lên Redis production. Cần test tranh chấp nhiều client, connection loss, timeout, retry và eviction/TTL theo cách có kiểm soát.

### 15.2. Chỉ số cần quan sát

| Chỉ số | Vì sao cần |
|---|---|
| p50/p95/p99 request latency | Độ trễ người dùng, đặc biệt tail latency |
| Round trips/operation | Pipeline/script có thể giảm chờ mạng |
| Redis command execution time | Phân biệt CPU Redis và RTT client |
| Throughput/QPS | Hiệu quả dưới tải tăng |
| Transaction abort rate | Số lần `WATCH` phát hiện contention |
| Retry rate và retry success | Tránh retry storms khi khóa nóng |
| Lua/Function runtime | Script chậm có thể chặn các client khác |
| Memory/response queue | Pipeline lớn có thể gây tốn bộ nhớ |
| Error rates theo loại | WRONGTYPE, EXECABORT, NOSCRIPT, CROSSSLOT, NOPERM |
| Invariant violations | Chứng cứ quan trọng nhất về tính đúng |
| Failover/RPO/RTO | Xác định mức mất dữ liệu khi sự cố |

### 15.3. Công cụ Redis thường dùng

~~~redis
INFO commandstats
INFO clients
INFO memory
SLOWLOG GET 10
LATENCY LATEST
CLIENT LIST
~~~

Các lệnh `INFO`, `SLOWLOG`, `LATENCY`, `CLIENT LIST` có thể bị ACL giới hạn. `SLOWLOG` ghi lại **thời gian thực thi trên Redis** vượt ngưỡng, không tính thời gian mạng/connection pool. `LATENCY LATEST` dựa trên latency monitor đã được cấu hình.

Không chạy `MONITOR` kéo dài trên môi trường có lưu lượng lớn hoặc dữ liệu nhạy cảm; nó có thể tạo overhead và tiết lộ lệnh/giá trị qua log của người quan sát.

### 15.4. Khuyến nghị tối ưu thứ tự lựa chọn

1. Tìm primitive **lệnh đơn** thay cho GET–SET hoặc check-then-add.
2. Nếu nhiều thao tác độc lập, dùng **pipeline/batch** với giới hạn kích thước.
3. Nếu cần group execution cố định, dùng `MULTI/EXEC` và kiểm tra runtime errors.
4. Nếu cần kiểm soát phiên bản từ client, dùng `WATCH` với retry giới hạn.
5. Nếu cần branch/condition nhiều key ngay trên server, dùng Lua/Function ngắn với test lỗi.
6. Chỉ tăng độ phức tạp sau khi đã đo tính đúng, contention, latency và giới hạn cluster.

## 16. Bảo mật và thao tác an toàn

Không nhận tên key tùy ý từ người dùng để đưa thẳng vào `EVAL`. Hãy kiểm tra ownership, tenant và key pattern. Dùng ACL để giới hạn các lệnh cần thiết; gọi `EVAL`/`FCALL` có thể bị chính sách hạn chế, không nên dùng admin credential cho mọi request.

Đối với Redis Cluster, kiểm tra các key được truyền có đúng slot theo contract. Không bật hoặc nạp Redis Function mới trên production ngoài quy trình change management.

Dữ liệu như token, PII, thông tin thanh toán có thể xuất hiện trong argument của script/transaction và log. Không ghi nguyên văn giá trị nhạy cảm vào SLOWLOG, telemetry hoặc báo cáo lỗi nếu có thể tránh.

Không viết script không giới hạn vòng lặp, duyệt hàng triệu key hay cố tình giữ Redis bận; một script chậm có thể ảnh hưởng hệ thống cùng chia sẻ instance. Đặt giới hạn request size, số key, timeout, quyền và áp dụng code review.

## 17. Những lỗi thường gặp

| Triệu chứng | Nguyên nhân | Hướng giải quyết |
|---|---|---|
| Counter thiếu lượt | Java `GET → SET` bị lost update | `INCR`/`INCRBY` |
| Pipeline chạy nhanh nhưng tồn kho âm | Pipeline không kiểm tra điều kiện nguyên tử | Lua/Function hoặc WATCH |
| `EXEC` trả danh sách có lỗi | Một lệnh runtime failed, write khác vẫn thực thi | Validate precondition; kiểm tra từng kết quả; reconciliation |
| `EXECABORT` | Lỗi lúc queue trong MULTI | Sửa cú pháp/lệnh trước khi thử lại |
| `EXEC` trả nil | WATCH phát hiện key thay đổi/hết hạn | Retry có giới hạn, đọc lại từ đầu |
| WATCH nhiều lần abort | Hot key/contended workload | Giảm phạm vi WATCH, dùng script nếu phù hợp |
| Lua báo lỗi nhưng key đã thay đổi | Script không rollback write trước lỗi | Validate trước write; thiết kế bù |
| `NOSCRIPT` | Script cache không còn/không được nạp ở node | Nạp lại script hoặc cơ chế deployment hỗ trợ |
| `CROSSSLOT` | Transaction/script chạm nhiều slot | Chọn hash tag đúng aggregate |
| Pipelined response parse sai | Mỗi lệnh có reply riêng, EXEC trả array | Parse theo thứ tự và kiểu |
| Connection được pool trả về khi còn MULTI/WATCH | Cleanup connection chưa đúng | Kết thúc transaction/unwatch, đóng connection lỗi |
| Request timeout nhưng counter tăng hai lần | Retry sau kết quả không rõ | Idempotency ID, tránh retry mù |
| Redis latency tăng đột ngột | Lua quá dài hoặc pipeline batch khổng lồ | Giới hạn tác vụ, đo p99 và memory |
| Failover làm mất cập nhật | Mức persistence/replication chưa đủ theo SLA | Thiết kế RPO, backup, xác nhận và đối soát |
| Đăng ký user trùng nhưng ghế giảm | Giảm `remaining` dù `SADD` trả 0 | Kiểm tra membership cùng lần thực thi |
| Job lock bị xóa nhầm | `DEL` lease không xác minh chủ sở hữu | So sánh owner token trong script để xóa an toàn |

## 18. Bài thực hành

**Môi trường:** Redis học tập, dùng prefix `app:lab:`. Không xóa database hoặc chạy benchmark trên instance chia sẻ production.

### Bài 1 — Counter: GET/SET vs INCR

Tạo `counter=0` và hai client, cùng đọc một giá trị rồi cùng ghi số vừa tăng. Ghi nhận kết quả có thể bị mất cập nhật. Sau đó thử hai client gọi `INCR` mỗi client một lần.

**Yêu cầu:** giải thích vì sao `INCR` nguyên tử, nhưng retry sau network timeout vẫn cần idempotency nếu counter đại diện cho event nghiệp vụ.

### Bài 2 — Pipeline: giảm RTT nhưng không nguyên tử

Dùng Jedis `PipelineDemo`, tăng ba counter và đọc ba key qua pipeline. So sánh thời gian gọi tuần tự và pipelined trong cùng network/RPS.

**Yêu cầu:** cho ví dụ nếu một lệnh trong pipeline báo `WRONGTYPE`, điều gì xảy ra với các lệnh khác? Vì sao GET–DECR–SADD trong cùng pipeline vẫn không đủ bảo đảm còn chỗ?

### Bài 3 — MULTI/EXEC và lỗi runtime

~~~redis
SET app:lab:exercise:bad hello
DEL app:lab:exercise:ok
MULTI
SET app:lab:exercise:ok yes
INCR app:lab:exercise:bad
GET app:lab:exercise:ok
EXEC
GET app:lab:exercise:ok
~~~

**Yêu cầu:** giải thích vì sao `GET app:lab:exercise:ok` vẫn thấy `yes` dù `INCR` trong transaction lỗi. So sánh với một lỗi cú pháp khiến `EXECABORT` trước khi thực thi.

### Bài 4 — WATCH bị abort khi concurrent write

Client A `WATCH key` và `GET`; client B sửa key; client A `MULTI/SET/EXEC`. Quan sát kết quả `EXEC` trả nil, sau đó thử lại nếu B không ghi.

**Yêu cầu:** phân biệt WATCH với lock, giải thích tại sao retry phải đọc lại trạng thái và vì sao key hết TTL cũng cần xử lý.

### Bài 5 — Lua giảm số chỗ

Dùng script `ConditionalDecrementDemo` để bảo đảm không giảm dưới 0. Thử từ giá trị 1, gọi hai lần. Sau đó mở rộng script quản lý Set enrolled và không giảm nếu user đã đăng ký.

**Yêu cầu:** xác định những type checks nào phải làm trước write; thử nghiệm lỗi runtime trong script và giải thích vì sao không rollback.

### Bài 6 — Same-slot keys trên Redis Cluster

Thiết kế hai key cho lớp `redis101` với chung hash tag `{redis101}`; kiểm tra `CLUSTER KEYSLOT`. So sánh với hai key có tag khác nhau.

**Yêu cầu:** giải thích tại sao MULTI/EVAL đa key khác slot không tự biến thành giao dịch phân tán. Nêu rủi ro hotspot nếu mọi lớp cùng một hash tag.

### Bài 7 — Retry sau mất kết nối

Giả sử `EVAL` đã thực thi thành công nhưng client không nhận reply. Hãy thiết kế idempotency key dựa trên `requestId` để không trừ số chỗ lần hai.

**Yêu cầu:** nêu thời hạn lưu requestId, cách xử lý retry, nghĩa của trạng thái không rõ kết quả và cơ chế đối soát khi client chết.

### Bài 8 — Benchmark và xác minh invariant

Với `capacity=100`, mô phỏng 500 request gồm ID lặp và ID khác nhau. So sánh phiên bản read-check-write, WATCH/MULTI và Lua.

**Yêu cầu:** đo số request thành công, số user duy nhất, remaining, số lần WATCH abort, p95/p99, CPU và độ trễ. **Điều kiện PASS:** không âm, không đăng ký trùng, không lệch số ghế.

### Bài 9 — Khi nào không dùng Redis transaction?

Một yêu cầu gồm ghi đơn hàng ở database, trừ tồn kho và gửi email. Hãy giải thích vì sao pipeline, MULTI/EXEC hoặc Lua trong Redis không tạo transaction xuyên các hệ thống đó.

**Yêu cầu:** phác thảo outbox, idempotency và quy trình retry/bù phù hợp; nêu nguồn dữ liệu có thẩm quyền để đối soát.

## 19. Câu hỏi tự kiểm tra

1. Redis xử lý một lệnh `INCR` nguyên tử theo nghĩa nào?
2. Vì sao `GET → tính ở Java → SET` có thể mất cập nhật?
3. Pipeline giải quyết vấn đề gì? Nó có bảo đảm không có lệnh khác xen giữa batch không?
4. `MULTI` có thực thi ngay lệnh đã queue hay chờ `EXEC`?
5. Có thể dùng kết quả `GET` trong MULTI để rẽ nhánh Java trước EXEC không?
6. `EXEC` bảo đảm tính cách ly như thế nào?
7. Lỗi runtime trong một lệnh EXEC có rollback các write trước đó không?
8. `DISCARD` khác một rollback sau EXEC ở điểm nào?
9. WATCH khóa key hay phát hiện thay đổi để abort?
10. Khi WATCH phát hiện thay đổi, `EXEC` trả gì và ứng dụng nên làm gì?
11. Vì sao WATCH cùng key trên hai connection khác nhau không tạo một transaction client hoàn chỉnh?
12. Lệnh nào nên dùng nếu chỉ cần tăng counter hoặc thêm member duy nhất?
13. Khi nào Lua/Function tốt hơn WATCH/MULTI?
14. Lua script có thể đọc và rẽ nhánh theo giá trị vừa đọc không?
15. Vì sao “Lua atomic” không đồng nghĩa rollback khi script lỗi?
16. `EVALSHA` có thể gặp `NOSCRIPT` trong những điều kiện nào?
17. Redis Functions có mục tiêu quản lý vòng đời logic khác `EVAL` thế nào?
18. Redis Cluster giới hạn key đa khóa trong transaction/script như thế nào?
19. Vì sao timeout không chứng minh request chưa được Redis thực hiện?
20. Tại sao retry `INCR` không tự bảo đảm exactly-once?
21. Khi nào pipeline và transaction được kết hợp?
22. Chỉ số nào quan trọng khi đo contention, đặc biệt WATCH abort rate?
23. Vì sao một script xử lý triệu member có thể làm chậm client khác?
24. Vì sao Redis transaction không tự tạo transaction với email/database ngoài Redis?
25. Với capacity=100, những invariant nào phải kiểm chứng sau bài test concurrent?

## 20. Tóm tắt nguyên tắc thiết kế

| Nếu nhu cầu là… | Chọn trước |
|---|---|
| Một cập nhật đã có primitive nguyên tử | **Lệnh đơn** (`INCR`, `SADD`, `SET NX EX`...) |
| Nhiều request độc lập cần ít round trip | **Pipeline**, chia batch phù hợp |
| Nhóm lệnh có thứ tự, không xen lệnh khác khi thực thi | **MULTI/EXEC**, kiểm tra lỗi từng lệnh |
| Read–check–write optimistic dựa trên version/key hiện tại | **WATCH + MULTI/EXEC**, retry có giới hạn |
| Rẽ nhánh theo trạng thái Redis rồi cập nhật nhiều key cùng slot | **Lua EVAL / Redis Function** ngắn, validate trước write |
| Giao dịch giữa Redis và database/email hoặc xuyên nhiều shard | **Thiết kế giao dịch/compensation phù hợp**, không chỉ các cơ chế trên |

**Ghi nhớ:** **lệnh đơn** giải quyết atomicity của một primitive, **pipeline** giảm round trip chứ không tạo transaction, **MULTI/EXEC** cách ly chuỗi lệnh khi thực thi nhưng không rollback lỗi runtime, còn **Lua/Redis Functions** cho phép logic điều kiện nguyên tử ngay tại Redis nhưng cũng không rollback các write trước lỗi. `WATCH` bổ sung optimistic concurrency, không phải khóa độc quyền. Để hệ thống đúng khi cạnh tranh, hãy bảo vệ invariant, đặt key liên quan cùng slot khi cần, kiểm soát retry/idempotency, TTL, quyền ACL và mức độ bền dữ liệu. Tối ưu latency chỉ có giá trị khi kết quả nghiệp vụ vẫn chính xác.
