# Mất kết nối trước hoặc sau EXEC và kết quả không xác định trong Redis

Trong Redis, **MULTI/EXEC** cho phép xếp nhiều lệnh vào một giao dịch và yêu cầu server thực thi chúng liên tiếp mà không để lệnh của client khác xen vào. Điều này giải quyết một phần bài toán đồng thời, nhưng không tự giải quyết sự cố mạng. Khi client gửi **EXEC** rồi mất kết nối, câu hỏi khó nhất không phải “có kết nối lại được không”, mà là **“Redis đã thực thi giao dịch hay chưa?”**.

Tình huống này có hậu quả trực tiếp với các lệnh không lặp lại an toàn như **INCRBY**, **DECRBY**, **LPUSH**, **XADD \***, cập nhật số dư giả lập, cấp sequence hoặc ghi một sự kiện nghiệp vụ. Nếu client tự gửi lại transaction sau timeout, cùng một tác dụng phụ có thể xảy ra hai lần. Nếu client coi timeout là thất bại chắc chắn và bỏ qua việc đối soát, trạng thái phía ứng dụng lại có thể lệch với Redis.

Bài thuộc chương **Giao dịch và đồng thời** của module Redis. Nội dung phân tích đúng ranh giới của **MULTI/EXEC, WATCH, network timeout, retry, idempotency, Redis Cluster, replication, persistence và Java client**, từ đó xây quy trình phục hồi có thể kiểm chứng thay vì phỏng đoán từ exception.

## 1. Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **lệnh đã được QUEUED** với **lệnh đã được EXEC thực thi**.
2. Nêu rõ ba trường hợp: **mất kết nối trước khi gửi EXEC**, **trong lúc gửi EXEC** và **sau khi Redis thực thi nhưng trước khi client nhận phản hồi**.
3. Giải thích vì sao một **client-side timeout** không phải bằng chứng server đã hủy giao dịch.
4. Phân biệt **atomic execution**, **khả năng quan sát kết quả**, **durability** và **exactly-once nghiệp vụ**.
5. Chọn chiến lược retry an toàn cho lệnh idempotent và non-idempotent.
6. Thiết kế **request ID**, dấu vết xử lý hoặc nguồn sự thật để đối soát sau kết quả bất định.
7. Nhận diện tác động của WATCH, connection pooling, Java/Lettuce, Redis Cluster và failover.
8. Thử nghiệm fault injection trong Redis local/staging để xác minh ứng dụng không nhân đôi tác dụng phụ.

Một nguyên tắc xuyên suốt: **không nhận được phản hồi EXEC không đồng nghĩa EXEC không chạy**.

## 2. MULTI/EXEC thật sự đảm bảo điều gì?

Cú pháp cơ bản:

~~~redis
MULTI
command1
command2
EXEC
~~~

Ví dụ tăng hai counter trong một transaction:

~~~bash
redis-cli
127.0.0.1:6379> MULTI
OK
127.0.0.1:6379> INCRBY lab:tx:orders 1
QUEUED
127.0.0.1:6379> INCRBY lab:tx:events 1
QUEUED
127.0.0.1:6379> EXEC
1) (integer) 1
2) (integer) 1
~~~

Các phần prompt và phản hồi chỉ mang tính minh họa. Trên một Redis test trống, mỗi counter ban đầu được tạo khi INCRBY thực thi.

**MULTI** bắt đầu chế độ transaction trên connection hiện tại. Các lệnh sau đó thường được **xếp hàng**; server trả **QUEUED** thay vì thực hiện tác dụng của lệnh ngay. **EXEC** yêu cầu chạy toàn bộ hàng đợi theo thứ tự.

### 2.1. Atomic execution và isolation

Redis thực thi chuỗi lệnh của một transaction theo thứ tự trên primary, không xen các lệnh của client khác giữa những lệnh thuộc EXEC đó. Những client khác không nhìn thấy trạng thái trung gian do các lệnh ngoài transaction xen vào.

**Nhưng atomic execution không có nghĩa rollback như một database ACID đầy đủ.** Một lệnh trong EXEC có thể lỗi lúc thực thi mà những lệnh khác vẫn được thực hiện. Redis không tự đảo ngược các ghi thành công trước đó.

### 2.2. QUEUED không phải đã commit

~~~redis
MULTI
INCR lab:tx:counter
~~~

Nếu chưa có **EXEC**, server chỉ mới xếp lệnh INCR trong transaction trên connection. Đọc counter qua một connection khác sẽ không thấy giá trị tăng do lệnh đang QUEUED đó.

Nếu connection bị đóng trước khi EXEC thực sự được xử lý, transaction đang xếp hàng bị bỏ, không thực thi những thay đổi đã QUEUED.

### 2.3. EXEC không đảm bảo dữ liệu đã bền vững qua mọi sự cố

Một EXEC hoàn tất trên primary không tự có nghĩa:

- Tất cả replica đã nhận và lưu thay đổi.
- AOF đã fsync tới đĩa theo mức durability mong muốn.
- Database nghiệp vụ ngoài Redis đã commit.
- Client chắc chắn đã nhận được kết quả.
- Transaction có thể tự động được phát lại an toàn sau timeout.

Cần tách rõ **thực thi nguyên tử**, **phản hồi quan sát được**, **replication/persistence** và **hiệu quả nghiệp vụ**.

## 3. Ba thời điểm mất kết nối cần phân biệt

Đặt tình huống có hai lệnh:

~~~redis
MULTI
INCRBY lab:tx:counter 10
LPUSH lab:tx:audit "applied-10"
EXEC
~~~

Giả sử cả hai key đúng kiểu và không có lệnh khác đang tác động.

| Thời điểm mất kết nối | Điều client biết chắc | Có thể đã ghi dữ liệu không? |
| --- | --- | --- |
| Sau MULTI/QUEUED, **chắc chắn chưa gửi EXEC** | Server chưa được yêu cầu chạy hàng đợi | **Không**, đối với những lệnh chỉ đang QUEUED |
| Trong lúc gửi EXEC hoặc khi client không chắc lệnh đã tới server | Client không biết Redis đã nhận EXEC hay chưa | **Có thể có hoặc không** |
| Redis đã nhận và xử lý EXEC, phản hồi bị mất trên mạng | Client không thấy kết quả, server có thể đã thực thi | **Có**, và có thể đã hoàn tất |
| Client nhận được mảng kết quả EXEC đầy đủ | Biết server đã xử lý transaction và có từng kết quả lệnh | **Có**, theo kết quả, nhưng durability vẫn là vấn đề riêng |
| Client nhận EXEC bị hủy do WATCH | Biết transaction không được thực thi theo điều kiện WATCH đó | **Không** đối với lệnh đã QUEUED trong EXEC bị hủy |

**Cụm từ “trước EXEC” phải được hiểu chính xác.** Nếu ứng dụng chưa gọi hàm exec() nhưng driver đã tự động buffer/replay lệnh, hoặc có một luồng khác dùng chung connection, không thể suy luận chỉ từ vị trí dòng code. Điều quan trọng là **EXEC đã được phát ra và xử lý trên connection hay chưa**.

## 4. Timeline: mất kết nối trước khi EXEC tới Redis

Một trường hợp rõ ràng:

~~~text
Client                              Redis primary
  |                                    |
  |---- MULTI ------------------------>|
  |<--- OK ----------------------------|
  |---- INCRBY counter 10 ------------>|
  |<--- QUEUED ------------------------|
  |---- LPUSH audit event ------------>|
  |<--- QUEUED ------------------------|
  |                                    |
  X  Connection bị đóng               |
                                       |
                              Bỏ hàng đợi transaction
                              của connection bị đóng
~~~

**Điều kiện quan trọng:** có bằng chứng chắc chắn rằng **EXEC chưa từng được gửi/được Redis xử lý**.

Trong trường hợp ấy, các lệnh xếp hàng sau MULTI **không được thực thi**. Redis bỏ state transaction khi connection đóng. Client có thể bắt đầu một transaction mới nếu nghiệp vụ cho phép và đã xác minh rằng không có lệnh thực thi độc lập nào xảy ra trước MULTI.

### 4.1. Những câu không nên nói

Không nên nói:

- “Redis tự rollback các lệnh đã ghi.” Ở đây các lệnh **chưa hề ghi**, do chỉ QUEUED.
- “Mọi thao tác trước khi mất mạng đều chưa chạy.” Các lệnh **đã thực thi trước MULTI** có thể đã chạy.
- “Chỉ cần DISCARD trên connection mới.” Connection mới không mang hàng đợi transaction cũ; DISCARD trên đó không hủy bất kỳ giao dịch đã gửi EXEC trên connection cũ.

### 4.2. Khi exception xuất hiện ở bước QUEUED

Nếu client nhận lỗi khi gửi lệnh thứ hai trong transaction, code có thể biết chưa gọi EXEC ở tầng ứng dụng. Nhưng trước khi kết luận an toàn để thử lại, cần xác định driver **không tự động gửi EXEC**, không tái sử dụng sai connection và không chạy các bước độc lập đã có tác dụng phụ.

Nếu xảy ra một **queue-time error** đã được server xác nhận, transaction có thể bị đánh dấu lỗi để EXEC sau đó báo **EXECABORT**. Điều này khác với lỗi mạng không nhận được bất kỳ phản hồi nào.

## 5. Timeline: gửi EXEC rồi mất phản hồi

Đây là trường hợp trọng tâm:

~~~text
Client                              Redis primary
  |                                    |
  |---- MULTI ------------------------>|
  |<--- OK ----------------------------|
  |---- INCRBY counter 10 ------------>|
  |<--- QUEUED ------------------------|
  |---- LPUSH audit event ------------>|
  |<--- QUEUED ------------------------|
  |---- EXEC ------------------------->|
  |                               Chạy transaction
  |                               counter tăng 10
  |                               audit thêm event
  |<--- response EXEC -----------------X  Mạng đứt
  |
  X  Client timeout, không biết kết quả
~~~

Ở thời điểm client nhận lỗi kết nối hoặc timeout, **Redis có thể đã thực thi toàn bộ transaction**, nhưng phản hồi không về tới client.

Một khả năng khác:

~~~text
Client gửi EXEC
Mạng bị lỗi trước khi Redis nhận đủ request
Redis đóng connection và bỏ transaction
Client cũng nhận timeout
~~~

**Cùng một loại exception phía client có thể đại diện cho hai kết quả server khác nhau.** Không thể chỉ dựa vào thông báo “connection reset”, “timeout” hoặc “broken pipe” để kết luận lệnh đã hoặc chưa commit.

### 5.1. TCP write không đồng nghĩa server execution

Một lần write vào socket hoặc driver trả “write accepted” có thể chỉ nghĩa bytes đã được đưa vào buffer mạng. Nó không chứng minh Redis đã parse và chạy EXEC.

Ngược lại, việc write phía client báo lỗi cũng không luôn chứng minh **không byte nào** của EXEC đã tới Redis. Ranh giới giữa client buffer, TCP stack, network và Redis parser là nơi trạng thái trở nên bất định.

### 5.2. Kết luận đúng phải là UNKNOWN

Nếu client đã cố gửi EXEC nhưng không nhận phản hồi hoàn chỉnh, hãy xem **trạng thái thực thi là UNKNOWN** cho tới khi có cách đối soát phù hợp.

Đừng tự đánh dấu FAILED để rồi gửi lại một transaction không idempotent. Cũng đừng tự đánh dấu SUCCESS chỉ vì Redis thường xử lý nhanh.

## 6. Bảng trạng thái cho client: xác định và không xác định

Một ứng dụng nên có mô hình trạng thái rõ ràng:

| Trạng thái | Bằng chứng | Hành động |
| --- | --- | --- |
| **NOT_SUBMITTED** | Chắc chắn chưa gửi EXEC | Có thể chuẩn bị thực hiện lần đầu |
| **EXEC_REJECTED** | Redis trả lỗi khiến transaction bị hủy trước khi thực thi | Điều tra lỗi rồi quyết định retry |
| **WATCH_CONFLICT** | EXEC trả nil/null do WATCH bị thay đổi | Đọc lại dữ liệu và tính lại transaction |
| **EXEC_COMPLETED** | Nhận phản hồi EXEC đầy đủ; kiểm tra từng kết quả | Ghi nhận kết quả, vẫn kiểm tra lỗi từng lệnh |
| **EXEC_UNKNOWN** | Đã cố gửi EXEC nhưng mất reply/connection | Đối soát; chỉ retry qua cơ chế idempotent |
| **BUSINESS_COMMITTED** | Có bằng chứng durable từ hệ thống nguồn sự thật | Trả kết quả nghiệp vụ, tránh làm lại tác dụng phụ |

**EXEC_COMPLETED khác BUSINESS_COMMITTED** khi tác dụng phụ nghiệp vụ còn ở ngoài Redis, hoặc khi mức replication/persistence của Redis chưa đáp ứng mục tiêu.

### 6.1. Đừng suy diễn từ exception class

Một Redis client có thể ném:

- ConnectionException khi socket đóng.
- CommandTimeoutException khi chờ phản hồi quá thời hạn.
- CancellationException khi application request bị hủy.
- Exception wrapper do connection pool hoặc framework ném.

Những lớp lỗi này là **triệu chứng ở phía client**, không phải bản ghi xác nhận kết quả EXEC trên Redis.

### 6.2. Hủy Future không phải hủy server command

Nếu một request HTTP bị cancel sau khi driver gửi EXEC, việc hủy Java Future không đảm bảo Redis hủy transaction. Server có thể tiếp tục xử lý và phản hồi vào một connection mà ứng dụng đã đóng hoặc không còn đọc.

## 7. Vì sao retry nguyên transaction có thể gây nhân đôi?

Ví dụ một worker cập nhật counter:

~~~redis
MULTI
INCRBY stats:paid-orders 1
LPUSH audit:paid-orders order-1001
EXEC
~~~

Giả sử:

1. Lần gửi đầu thực thi thành công, nhưng client không nhận reply.
2. Client reconnect và chạy lại cùng transaction.
3. Counter tăng **hai** và danh sách audit chứa **hai** phần tử order-1001.

Redis đã thực thi chính xác hai transaction mà client gửi. Lỗi nằm ở **chính sách retry**, không phải Redis bất nhất.

### 7.1. Retry lệnh nào thường an toàn hơn?

| Lệnh/tác vụ | Nếu lặp lại cùng tham số | Nhận xét |
| --- | --- | --- |
| **GET / HGET / ZSCORE** | Không ghi dữ liệu | Thường retry đọc được, nhưng kết quả có thể đã thay đổi |
| **SET key cố định value cố định** | Trạng thái giá trị cuối thường giống nhau | TTL/version/side effects phải được xét riêng |
| **HSET field cố định value cố định** | Giá trị cuối thường giống nhau | Không chứng minh một workflow nhiều bước idempotent |
| **SADD member cố định** | Không thêm member trùng | Có thể là thao tác trạng thái idempotent |
| **ZADD cùng member và score** | Giá trị cuối tương tự | Cần xem điều kiện NX/XX/GT/LT và logic ngoài Redis |
| **DEL cùng key** | Xóa lặp lại thường cùng trạng thái cuối | Giá trị trả về/lifecycle có thể khác |
| **INCR / INCRBY / DECRBY** | Thay đổi thêm mỗi lần | **Không retry mù** |
| **LPUSH / RPUSH** | Thêm bản ghi lặp | **Không retry mù** |
| **XADD key * ...** | Sinh entry ID mới khi lặp | **Không retry mù** |
| **Thanh toán/đặt hàng gọi API ngoài** | Có thể tác dụng phụ lặp | Cần idempotency toàn luồng |

Ngay cả **SET key value EX 60** lặp lại cũng có thể **gia hạn TTL**, không hoàn toàn tương đương một lần ghi xét theo thời gian. “Lệnh có cùng trạng thái cuối” và “workflow an toàn để retry” không phải lúc nào cũng giống nhau.

## 8. Trạng thái WATCH và điều kiện giao dịch

**WATCH** cung cấp cơ chế optimistic concurrency control:

~~~redis
WATCH key [key ...]
MULTI
...
EXEC
~~~

Nếu watched key bị thay đổi giữa WATCH và EXEC theo các quy tắc Redis, EXEC **bị hủy** và trả kết quả tương ứng, thường được client biểu diễn là nil/null.

Ví dụ:

~~~text
Client A: WATCH lab:stock:sku-1
Client A: GET lab:stock:sku-1  -> 10
Client B: DECR lab:stock:sku-1 -> 9
Client A: MULTI
Client A: SET lab:stock:sku-1 9
Client A: EXEC -> nil (abort do WATCH conflict)
~~~

Dữ liệu ví dụ giả định một connection riêng cho mỗi client. Client A phải **đọc lại giá trị và tính lại** dựa trên state mới, không gửi lại vô điều kiện con số 9 đã tính cũ.

### 8.1. WATCH cũng phụ thuộc connection

WATCH, MULTI và EXEC đều gắn với **cùng một connection**. Nếu mất connection trước EXEC, trạng thái WATCH/MULTI trên connection cũ không thể “tiếp tục” ở connection mới.

Trên connection mới, ứng dụng phải thiết lập WATCH, đọc lại dữ liệu, rồi tạo transaction mới. Không giữ giá trị đã đọc trước lỗi mạng và giả định điều kiện WATCH cũ còn hiệu lực.

### 8.2. WATCH không giải quyết EXEC_UNKNOWN

Nếu client đã gửi EXEC và mất reply, có thể:

- EXEC bị hủy vì conflict WATCH.
- EXEC thực thi thành công.
- EXEC chưa tới server.

Không có reply thì client chưa biết tình huống nào. **WATCH giảm lost update khi nhìn thấy kết quả**, nhưng không biến timeout sau EXEC thành bằng chứng transaction đã abort.

### 8.3. Key expire và WATCH

Redis xem thay đổi của watched keys như tín hiệu có thể hủy transaction; những thay đổi do expiration/eviction cũng cần được xét theo semantics và phiên bản (từ Redis 6.0.9, expiration có thể làm WATCH abort). Không suy luận WATCH chỉ theo các lệnh SET do ứng dụng trực tiếp gửi.

## 9. Lỗi lúc QUEUED và lỗi lúc thực thi EXEC

Có hai nhóm lỗi rất khác:

### 9.1. Queue-time errors

Ví dụ một lệnh sai cú pháp hoặc arity trong transaction:

~~~redis
MULTI
SET lab:tx:ok value
INCRBY lab:tx:counter
EXEC
~~~

Trong ví dụ, **INCRBY** thiếu đối số increment; server có thể trả lỗi ngay khi queue lệnh. Redis đánh dấu transaction không thể EXEC, và EXEC trả **EXECABORT** theo semantics tương ứng.

**Trường hợp này không đồng nghĩa timeout.** Ứng dụng có phản hồi lỗi xác định từ Redis và không nên coi transaction đã ghi một phần vì queue-time error.

### 9.2. Runtime errors trong EXEC

Giả sử key counter có kiểu String, còn key bad có kiểu List:

~~~redis
SET lab:tx:counter 0
LPUSH lab:tx:bad item
MULTI
INCR lab:tx:counter
INCR lab:tx:bad
INCR lab:tx:counter
EXEC
~~~

Hai lệnh INCR trên counter có thể thành công, trong khi INCR trên List lỗi WRONGTYPE ở giữa.

Kết quả EXEC là **mảng gồm kết quả từng lệnh**, trong đó có phần tử lỗi. Redis **không tự rollback** hai lần INCR thành công vì một lệnh khác thất bại.

### 9.3. Mất reply có thể che cả runtime error

Nếu connection rớt sau EXEC, client có thể không biết rằng một lệnh trong transaction đã lỗi. Do đó, một marker “đã gửi” hoặc “đã thấy EXEC bắt đầu” không đủ để chứng minh **mọi tác dụng phụ nghiệp vụ đều hoàn tất**.

**Kiểm tra từng phần tử của EXEC reply** khi nhận được; khi không nhận được, cần đối soát hậu trạng thái và ràng buộc dữ liệu.

## 10. Kịch bản tiền giả lập: chuyển điểm giữa hai tài khoản

Giả sử hai tài khoản điểm thưởng:

~~~text
wallet:A = 100
wallet:B = 50

Chuyển 10 điểm từ A sang B.
~~~

Một ví dụ chỉ để học MULTI/EXEC:

~~~redis
MULTI
DECRBY wallet:A 10
INCRBY wallet:B 10
EXEC
~~~

Nếu chạy một lần hợp lệ, trạng thái dự kiến:

~~~text
wallet:A = 90
wallet:B = 60
~~~

Nhưng nếu EXEC đã chạy và mất reply rồi client **gửi lại**, trạng thái có thể thành:

~~~text
wallet:A = 80
wallet:B = 70
~~~

Hai tài khoản vẫn cân đối theo tổng số điểm, nhưng người dùng bị chuyển **20 thay vì 10**.

**Đây không phải thiết kế ví điện tử production.** Ví dụ không có kiểm tra số dư không âm, điều kiện cạnh tranh, idempotency, audit và transaction xuyên database. Tài khoản tiền tệ hoặc điểm có nghĩa vụ pháp lý cần nguồn sự thật có giao dịch và đối soát phù hợp.

### 10.1. Chỉ GET sau timeout chưa đủ

Nếu sau timeout, ứng dụng đọc A=90 và B=60, điều này **có thể** là dấu hiệu transaction đã chạy, nhưng còn những tác vụ khác đang thay đổi hai key. Trạng thái cuối không luôn xác định duy nhất transaction nào đã xảy ra.

Ví dụ một lệnh khác chuyển ngược 10 điểm có thể che tác dụng của lần đầu. Chỉ so một giá trị counter hoặc hai số dư chưa chắc là bằng chứng mạnh về kết quả **của đúng request**.

### 10.2. Cần định danh thao tác riêng

Một giao dịch nghiệp vụ cần ID ổn định như **transferId=tx-1001**. Mọi lần retry phải sử dụng **cùng transferId**. Cần một dấu vết durable hoặc cơ chế kiểm tra nguyên tử theo transferId để không xử lý lần hai.

## 11. Mô hình trạng thái xử lý request có thể đối soát

Với request ID **op-1001**, ứng dụng có thể mô hình hóa:

~~~text
CREATED
   |
   v
SUBMITTING
   |
   +----> CONFIRMED_SUCCESS
   |
   +----> CONFIRMED_REJECTED
   |
   +----> UNKNOWN
              |
              v
          RECONCILING
              |
              +--> CONFIRMED_SUCCESS
              +--> CONFIRMED_REJECTED
              +--> NEEDS_MANUAL_REVIEW
~~~

**UNKNOWN là trạng thái nghiệp vụ hợp lệ**, không phải lỗi lập trình cần che giấu bằng câu trả lời “thất bại”. Cần cho phép API/worker lưu nó và tái kiểm tra.

### 11.1. Ba loại bằng chứng

1. **Phản hồi EXEC đầy đủ**: chứng minh server đã xử lý transaction trên connection đó và cho biết kết quả từng lệnh.
2. **Dấu vết xử lý theo operation ID**: cho biết request cụ thể đã được ghi nhận, nếu marker được ghi cùng cơ chế nguyên tử/idempotent với tác dụng phụ.
3. **Sổ cái hoặc record ở database nguồn**: thường đáng tin cậy hơn cho nghiệp vụ cần chính xác xuyên hệ thống.

Một dấu vết ghi riêng **sau** EXEC không phải bằng chứng đáng tin cậy nếu client có thể chết giữa EXEC và ghi marker. Một marker ghi **trước** tác dụng phụ cũng không chứng minh tác dụng phụ đã hoàn tất.

### 11.2. Kiểm tra một lần không xóa được race

Giả sử client timeout rồi GET marker nhưng không thấy. EXEC lần đầu có thể đang chờ xử lý hoặc phản hồi bị chậm; nếu gửi lại một transaction non-idempotent, hai lần có thể cùng chạy.

Vì vậy **“GET marker rồi retry nếu chưa có”** không an toàn nếu việc tạo marker và tác dụng phụ không được gắn bằng một ràng buộc nguyên tử/idempotent.

## 12. Thiết kế idempotency: một operation ID, một hiệu ứng

**Idempotency** trong ngữ cảnh này nghĩa là nhiều lần gửi **cùng yêu cầu nghiệp vụ** phải không tạo nhiều tác dụng phụ.

Hợp đồng tối thiểu:

- Mỗi request có **operationId** duy nhất trong một phạm vi xác định.
- Retry giữ **nguyên operationId và tham số nghiệp vụ**.
- Một operationId đã xử lý phải trả **kết quả nhất quán**, không thực hiện lại hiệu ứng.
- Nếu cùng operationId nhưng payload khác, phải từ chối hoặc báo conflict.
- Marker/dedup sống đủ lâu so với cửa sổ retry và yêu cầu pháp lý.
- Mất reply phải được giải bằng **retry vào một điểm xử lý idempotent**, không phải chạy lại command thô.

### 12.1. Idempotent state assignment

Nếu thao tác là:

~~~redis
SET profile:1001:status active
~~~

gửi lại cùng SET thường dẫn đến giá trị cuối giống nhau. Tuy nhiên timestamp/TTL, event subscriber hoặc workflow khác có thể khiến đây chưa phải giao dịch nghiệp vụ idempotent hoàn chỉnh.

### 12.2. Idempotent conditional creation

Đối với một object chỉ được tạo một lần:

~~~redis
SET order:1001:created 1 NX
~~~

Nếu tạo lại cùng key, Redis có thể từ chối lần thứ hai. Đây là một kỹ thuật trạng thái đơn giản, nhưng **SET NX một marker riêng không đủ** nếu còn có thao tác ghi counter hoặc database diễn ra độc lập.

### 12.3. Dùng operation ID làm khóa dedup

~~~text
dedup:{account42}:op-1001
counter:{account42}:total
~~~

Hash tag **{account42}** giúp hai key cùng slot nếu script/transaction multi-key trên Redis Cluster cần thực thi cùng nhau. Nhưng hash tag **không tự bảo đảm quyền tenant** và có thể gây hot shard nếu một tài khoản/cụm tài khoản có tải lớn.

## 13. Ví dụ Lua thực thi idempotent trên Redis

Một script có thể **kiểm tra marker và cập nhật counter** trong một lượt thực thi, để các request retry cùng operation ID không tăng counter lần hai ở điều kiện thông thường.

Ví dụ chỉ dành cho **counter thống kê trong môi trường test**, không phải giao dịch tiền:

~~~lua
-- KEYS[1]: dedup:{demo}:op-1001
-- KEYS[2]: counter:{demo}:total
-- ARGV[1]: increment dạng số nguyên
-- ARGV[2]: TTL marker tính bằng giây

local oldResult = redis.call('GET', KEYS[1])
if oldResult then
    return oldResult
end

-- Kiểm tra type để hạn chế lỗi runtime giữa các bước ghi.
local counterType = redis.call('TYPE', KEYS[2]).ok
if counterType ~= 'none' and counterType ~= 'string' then
    return redis.error_reply('counter key has wrong type')
end

local nextValue = redis.call('INCRBY', KEYS[2], ARGV[1])
redis.call('SET', KEYS[1], tostring(nextValue), 'EX', ARGV[2])
return tostring(nextValue)
~~~

Để chạy từ Redis CLI, có thể đặt nội dung script trong một lệnh EVAL có số key **2**. Không cần viết script ra file trong bài học này. Với Java, dùng API Redis scripting của client hoặc Redis Function phù hợp.

**Cần hiểu đúng giới hạn của ví dụ:**

1. Lua script giúp server thực hiện các lệnh liên tiếp **không xen lệnh client khác**; retry có cùng marker còn tồn tại sẽ trả kết quả trước.
2. **Lua không có rollback**: nếu INCRBY đã thành công nhưng SET marker báo lỗi runtime (ví dụ OOM hoặc lỗi cấu hình), tác dụng phụ counter có thể đã xảy ra mà marker chưa được lưu. Muốn dùng production phải kiểm soát và kiểm thử mọi lỗi có thể có, thiết kế thao tác/nguồn sự thật tránh trạng thái partial.
3. Nếu Redis failover làm mất một phần cập nhật đã phản hồi do replication/persistence, marker và counter có thể không phản ánh kết quả client từng thấy. Không coi script là durable exactly-once.
4. **TTL marker** phải dài hơn thời hạn có thể retry trễ; hết TTL rồi retry có thể tăng counter lần nữa.
5. **INCRBY** có thể lỗi với giá trị không hợp lệ, non-integer hoặc tràn signed 64 bit; phải validate trước và có chính sách lỗi.
6. Với Redis Cluster, **cả hai KEYS phải nằm cùng hash slot**; không tham chiếu key không khai báo trong script.

Script thể hiện ý tưởng **server-side atomic check-and-write**, không phải một thiết kế sổ cái bền vững với mọi tình huống.

## 14. Redis WATCH + MULTI vẫn cần operation ID

Một cơ chế optimistic locking có thể kiểm tra marker trước khi ghi:

~~~redis
WATCH dedup:{demo}:op-1001 counter:{demo}:total
GET dedup:{demo}:op-1001
MULTI
INCRBY counter:{demo}:total 1
SET dedup:{demo}:op-1001 done
EXEC
~~~

Trong ứng dụng thực tế:

1. WATCH những key tham gia điều kiện.
2. GET marker **trước MULTI**.
3. Nếu marker đã tồn tại, UNWATCH và trả kết quả đã ghi.
4. Nếu chưa có, xây transaction INCRBY và SET marker.
5. Gọi EXEC và đọc kết quả; nếu WATCH conflict, đọc lại và thử theo chiến lược.
6. Nếu EXEC_UNKNOWN, **không retry transaction INCRBY thuần túy**; bắt đầu lại quy trình WATCH/kiểm tra marker trên connection mới.

**Hạn chế:** WATCH bảo vệ optimistic concurrency trên primary khi connection còn sống, nhưng không tự giải quyết failover, mất phản hồi và runtime error bên trong EXEC. Khi giá trị counter sai kiểu hoặc OOM dẫn đến lỗi ở một lệnh, transaction có thể ghi partial như đã nêu.

### 14.1. Không sử dụng connection pool sai cách

WATCH, MULTI và EXEC phải nằm trên **cùng một physical connection**. Nếu Java lấy connection A cho WATCH, connection B cho GET/MULTI và connection C cho EXEC, logic concurrency không hoạt động như ý.

Trên Spring Data Redis, cần dùng **SessionCallback** hoặc cơ chế callback/connection binding tương ứng, không gọi các lệnh rời rạc qua template rồi mặc định pool giữ nguyên connection cho mọi request.

## 15. Khi cần database transaction và transactional outbox

Với nghiệp vụ thanh toán, đơn hàng, hạn mức tài chính hoặc điểm thưởng quan trọng, một cách thiết kế an toàn hơn là dùng **database nguồn sự thật** có ràng buộc duy nhất theo operation ID:

~~~sql
CREATE TABLE processed_operation (
    operation_id VARCHAR(100) PRIMARY KEY,
    payload_hash VARCHAR(128) NOT NULL,
    result_code  VARCHAR(50),
    created_at   TIMESTAMP NOT NULL
);
~~~

Một transaction ở database có thể:

1. Insert operation ID (unique).
2. Kiểm tra payload hash để từ chối trùng ID nhưng khác nội dung.
3. Thực hiện chuyển tiền/cập nhật trạng thái nghiệp vụ.
4. Ghi kết quả và event vào outbox trong cùng database transaction.
5. Commit; lần retry cùng ID đọc kết quả đã lưu.

Một publisher đọc outbox có thể cập nhật Redis cache/Stream qua cơ chế retry và dedup. Khi Redis EXEC_UNKNOWN, database vẫn có record của tác dụng nghiệp vụ chính, nên việc đối soát có nền tảng rõ ràng hơn.

### 15.1. Đừng gọi đây là transaction xuyên Redis và SQL

MULTI/EXEC không tạo atomic transaction giữa Redis và PostgreSQL/MySQL. Một workflow:

~~~text
Redis EXEC success
Database COMMIT fails
~~~

hoặc:

~~~text
Database COMMIT success
Redis EXEC reply lost
~~~

đều có thể xảy ra. Cần **outbox, saga, reconciliation hoặc idempotent consumers** tùy mục tiêu, không gọi MULTI/EXEC là giao dịch phân tán.

## 16. Java/Lettuce: phân biệt kết quả EXEC và lỗi mạng

Ví dụ Java 17+ sử dụng Lettuce với Redis standalone local. Đây là minh họa cho vấn đề **EXEC_UNKNOWN**, không phải mã triển khai ví điện tử.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisCommandTimeoutException;
import io.lettuce.core.RedisConnectionException;
import io.lettuce.core.TransactionResult;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public final class TransactionExample {

    public void incrementForDemo() {
        RedisClient client = RedisClient.create("redis://localhost:6379");
        boolean execAttempted = false;

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands = connection.sync();
            commands.multi();
            commands.incrby("lab:tx:counter", 1);

            // Đánh dấu trước khi gọi EXEC: lỗi sau điểm này
            // không được tự coi là transaction chưa chạy.
            execAttempted = true;
            TransactionResult result = commands.exec();
            System.out.println("EXEC result: " + result);

            // Ứng dụng thật cần kiểm tra transaction discarded
            // và từng phần tử lỗi trong EXEC reply.
        } catch (RedisConnectionException |
                 RedisCommandTimeoutException ex) {
            if (execAttempted) {
                System.err.println(
                    "EXEC_UNKNOWN: reconcile; do not blindly retry INCRBY"
                );
            } else {
                System.err.println(
                    "Disconnected before application called EXEC"
                );
            }
            // Không tự chạy lại incrementForDemo().
        } finally {
            client.shutdown();
        }
    }
}
~~~

**Những điểm cần chú ý:**

- Redis client có thể tự buffer/reconnect hoặc có cấu hình retry riêng. Biến **execAttempted** chỉ minh họa ý định ở tầng ứng dụng, **không phải bằng chứng giao thức tuyệt đối**.
- Nếu execAttempted đã true mà gặp timeout/connection loss, coi kết quả là **UNKNOWN**.
- Trong MULTI, phản hồi QUEUED không được hiểu là giá trị mới của INCRBY.
- Khi EXEC trả mảng kết quả, phải kiểm tra **từng phần tử**; một runtime error không được rollback tự động.
- Không dùng cùng connection transaction cho nhiều thread độc lập nếu driver không bảo đảm isolation ngữ nghĩa mong muốn.
- URI localhost chỉ dùng môi trường lab; production cần authentication, TLS, timeout, pooling và Redis Cluster config tương ứng.

### 16.1. Spring Data Redis và SessionCallback

Với **RedisTemplate/StringRedisTemplate**, Redis transaction cần đảm bảo các lệnh chạy trên cùng connection. **SessionCallback** là một cơ chế để ghép MULTI, thao tác và EXEC trong cùng session.

Nếu code chỉ:

~~~java
redisTemplate.multi();
redisTemplate.opsForValue().increment("lab:tx:counter");
redisTemplate.exec();
~~~

qua các lời gọi tách rời mà không có cách binding connection thích hợp, hành vi phụ thuộc cấu hình transaction support/connection của Spring Data Redis; không nên mặc định chúng dùng đúng một connection.

**Không retry Spring transaction callback chứa INCRBY nếu callback đã tới EXEC và mất phản hồi.** Cần một lớp service có operation ID/idempotency và trạng thái UNKNOWN thay vì một retry interceptor chung cho mọi RedisException.

### 16.2. Command timeout và HTTP deadline

Ví dụ HTTP gateway đặt timeout 1 giây, Redis client timeout 2 giây, còn request được hủy sau 1 giây. Redis có thể vẫn xử lý transaction sau khi HTTP client đã đóng kết nối.

Một thiết kế hợp lý cần:

- Deadline rõ từ HTTP đến Redis và database.
- Trạng thái pending/unknown có thể tra cứu bằng operation ID.
- Không gửi lại operation non-idempotent vì client HTTP đã retry.
- Ghi log theo correlation ID, transaction ID và stage gửi EXEC.
- Metrics cho tỷ lệ timeout và kết quả reconciliation.

## 17. Automatic retry, reconnect và command replay

Nhiều thư viện Redis có cơ chế **auto-reconnect**, queue command khi mất mạng, hoặc tự retry trong một số điều kiện. Cấu hình này hữu ích với GET/SET đơn giản, nhưng có thể gây khó hiểu khi kết hợp MULTI/EXEC.

### 17.1. Không giả định reconnect giữ transaction

Transaction state nằm trên Redis connection cũ. Sau reconnect, một connection mới không tự kế thừa hàng đợi MULTI hay WATCH trước đó. Nếu driver phát lại một phần lệnh hoặc application tự tiếp tục từ giữa workflow mà không thiết kế lại toàn bộ transaction, có thể nhận lỗi hoặc thay đổi ngữ nghĩa.

Phải xem cơ chế replay/offline queue của **phiên bản client đang dùng**, không suy ra từ tên tùy chọn “autoReconnect=true” rằng MULTI/EXEC sẽ an toàn.

### 17.2. Retry ở hai tầng có thể nhân đôi

Ví dụ:

~~~text
HTTP client retry do timeout
  ->
API service retry do Redis exception
  ->
Redis driver retry do reconnect
~~~

Nếu cả ba tầng đều lặp một transaction chứa INCRBY mà không chia sẻ operation ID và dedup đúng cách, tác dụng phụ có thể xảy ra nhiều lần.

Nên đặt **retry policy theo ngữ nghĩa thao tác**, không chỉ theo exception:

- Retry đọc idempotent với giới hạn và backoff.
- Retry write idempotent khi đã xét TTL/version và tác dụng phụ phụ trợ.
- Với write non-idempotent, chỉ retry qua **endpoint idempotent** có thể đối soát.
- Không retry vô hạn khi Redis/SQL đang quá tải.

### 17.3. Connection pool phải loại bỏ state hỏng

Nếu một connection đang trong MULTI rồi request Java lỗi trước EXEC, không được trả connection ấy về pool như một connection sạch nếu transaction chưa được DISCARD hoặc connection chưa được reset đúng cách.

Trên connection **còn sống**, **DISCARD** được dùng để bỏ các lệnh đang QUEUED và kết thúc transaction chưa EXEC:

~~~redis
DISCARD
~~~

Nếu connection đã chết, tạo connection mới; không cố DISCARD để “hủy EXEC đang chạy” trên Redis.

## 18. Redis Cluster và hash slot của transaction

Redis Cluster phân bố key theo **hash slot**. Transaction thao tác nhiều key phải tuân thủ giới hạn multi-key/same-slot của topology Redis Cluster đang chạy.

Ví dụ hai key có thể không cùng slot:

~~~text
wallet:accountA
wallet:accountB
~~~

Khi cần multi-key transaction và Redis Cluster, dùng hash tag có chủ đích:

~~~text
wallet:{group42}:accountA
wallet:{group42}:accountB
dedup:{group42}:op-1001
~~~

Tất cả key chứa **{group42}** được định tuyến về cùng slot. Nhưng điều này có thể tạo hot slot khi nhóm có lưu lượng rất lớn.

### 18.1. CROSSSLOT không đồng nghĩa EXEC_UNKNOWN

Nếu client nhận lỗi **CROSSSLOT** rõ ràng trước khi thực thi, đây là lỗi xác định về routing/key placement. Không nên trộn nó vào cùng trạng thái “Redis đã chạy nhưng mất reply”.

Tuy nhiên, nếu connection rớt và không nhận được bất kỳ reply nào sau khi đã cố gửi EXEC, **không thể suy ra chỉ vì cấu hình Cluster có vẻ đúng rằng transaction chắc chắn thành công**.

### 18.2. Failover giữa transaction và reply

Trong Redis Cluster/Sentinel, primary có thể fail ngay quanh thời điểm EXEC:

~~~text
Primary A nhận EXEC và xử lý
A chưa replicate đủ sang replica B
A mất kết nối / bị thay vai trò
B trở thành primary
Client reconnect tới B
~~~

Dữ liệu phía B có thể chưa chứa cập nhật cuối đã được A xử lý, tùy replication/persistence. **Một lệnh nguyên tử trên một primary không phải giao dịch consensus có durability tuyệt đối.**

## 19. WAIT, WAITAOF và giới hạn durability

Một số lệnh hỗ trợ quan sát mức độ sao chép/lưu bền sau thao tác ghi:

- **WAIT** chờ một số replica xác nhận đã nhận các write trước đó từ connection, theo semantics Redis.
- **WAITAOF** trên các phiên bản hỗ trợ (ví dụ Redis 7.2+) có thể chờ mức xác nhận ghi bền AOF ở local/replica theo tham số.

Nhưng cần nắm giới hạn:

1. **WAIT không biến Redis replication bất đồng bộ thành strong consistency** và không bảo đảm write không bị mất ở mọi kịch bản failover.
2. WAITAOF và AOF fsync tăng mức bảo đảm persistence theo cấu hình, **không tự giải quyết exactly-once nghiệp vụ**.
3. Nếu EXEC reply đã mất, client có thể không biết transaction đã chạy; gọi WAIT từ **connection mới** không phải cách thần kỳ xác nhận hiệu ứng của connection cũ.
4. Những lệnh wait có timeout và điều kiện trả về cần kiểm tra riêng; số lượng replica đáp ứng không phải bằng chứng giao dịch SQL ngoài Redis đã commit.
5. Không đặt WAIT/WAITAOF tùy tiện vào bên trong MULTI rồi kỳ vọng chúng cung cấp cùng semantics chờ như khi gọi bên ngoài theo tài liệu.

**Độ bền dữ liệu** và **khả năng xác định kết quả của một lần gửi request** là hai bài toán liên quan nhưng khác nhau.

## 20. Fault injection để kiểm thử EXEC_UNKNOWN

Không cần sự cố production mới kiểm tra được hành vi này. Trong một môi trường lab, có thể dùng network proxy, chaos testing hoặc một client kiểm thử chủ động đóng kết nối tại các thời điểm được xác định.

### 20.1. Ba điểm cắt

~~~mermaid
flowchart TD
    A["MULTI"] --> B["QUEUED commands"]
    B --> C{"Điểm cắt?"}
    C -->|Trước khi gửi EXEC| D["Known: chưa thực thi queued commands"]
    C -->|Đang gửi EXEC| E["UNKNOWN"]
    C -->|Sau khi Redis chạy EXEC, trước khi nhận reply| F["UNKNOWN từ phía client"]
    E --> G["Reconcile / idempotent retry"]
    F --> G
~~~

Kịch bản kiểm thử:

| Case | Fault injection | Điều cần kiểm tra |
| --- | --- | --- |
| **C1** | Đóng connection sau QUEUED, chắc chắn trước EXEC | Counter không tăng từ transaction ấy |
| **C2** | Ngắt kết nối đúng lúc gửi EXEC | Client ghi UNKNOWN, không retry mù |
| **C3** | Proxy bỏ phản hồi EXEC sau khi server xử lý | Counter tăng đúng một lần; ứng dụng ghi UNKNOWN rồi đối soát |
| **C4** | WATCH conflict được phản hồi | EXEC abort, ứng dụng đọc/tính lại |
| **C5** | Runtime WRONGTYPE trong EXEC | Không giả định rollback tất cả lệnh |
| **C6** | Replica failover quanh EXEC | Chạy reconciliation theo nguồn sự thật |
| **C7** | HTTP timeout rồi client retry cùng operationId | Không nhân đôi tác dụng phụ nếu handler idempotent |
| **C8** | Retry sau khi dedup marker hết TTL | Kiểm tra rủi ro trùng do cửa sổ dedup quá ngắn |

**Không cố gây failover hoặc đóng mạng production để minh họa.** Thử nghiệm nên dùng môi trường staging cách ly, dữ liệu giả lập và có khả năng reset.

### 20.2. Assertion đúng không chỉ là “có response”

Một test cần kiểm tra:

- Counter hoặc số dư sau mỗi case.
- Số lần operation ID được ghi nhận.
- Số event phát sinh với cùng business ID.
- Trạng thái API trả SUCCESS/FAILED/UNKNOWN phù hợp bằng chứng.
- Việc retry cùng operation ID trả kết quả nhất quán.
- Không có kết nối transaction hỏng bị trả về pool.
- Metrics/tài liệu vận hành thể hiện các unknown chưa được reconcile.

## 21. Runbook khi ứng dụng gặp timeout quanh EXEC

Trường hợp production trả lỗi mạng sau khi cố gửi EXEC, thực hiện quy trình:

### Bước 1 — Xác định phạm vi

Ghi nhận:

- Operation ID và loại tác vụ.
- Những key/command nằm trong transaction.
- Stage đã gửi MULTI, queued commands hay EXEC.
- Lỗi mạng/timeout và Redis node/slot liên quan.
- Client version, cấu hình retry, pooling, reconnect.
- Có WATCH hay không.
- Connection đã được đóng/reset chưa.

Không ghi secret, token hoặc payload nhạy cảm không cần thiết vào log.

### Bước 2 — Phân loại kết quả

- Nếu **chắc chắn EXEC chưa gửi** → NOT_SUBMITTED.
- Nếu **nhận EXECABORT hoặc WATCH nil rõ ràng** → transaction bị hủy theo ngữ nghĩa tương ứng.
- Nếu **nhận EXEC đầy đủ** → kiểm tra từng kết quả lệnh.
- Nếu **đã cố gửi EXEC nhưng mất reply** → EXEC_UNKNOWN.

### Bước 3 — Chặn retry non-idempotent

Tắt hoặc giới hạn retry tự động của workflow chứa INCRBY/LPUSH/XADD và các tác dụng phụ không lặp lại an toàn. Không sửa bằng cách “thêm sleep rồi thử lại” nếu chưa có dedup hoặc đối soát.

### Bước 4 — Đối soát theo operation ID

Ưu tiên kiểm tra record/dấu vết có ràng buộc nguyên tử hoặc database nguồn. Nếu chỉ có counter tổng, cần thận trọng vì những tác vụ đồng thời có thể làm mất khả năng xác định riêng request.

### Bước 5 — Phục hồi có kiểm soát

- Nếu đã commit: trả kết quả cũ, không thực thi lại.
- Nếu chắc chắn chưa commit: chỉ gửi qua đường xử lý idempotent.
- Nếu vẫn bất định: giữ UNKNOWN/NEEDS_REVIEW, không tự đoán.
- Nếu có lỗi runtime partial: xử lý reconciliation/compensation theo nghiệp vụ.

### Bước 6 — Ngăn tái phát

Bổ sung operationId/idempotency, cấu hình timeout phù hợp, connection binding, thử fault injection, cảnh báo và quy trình rollback/bù trừ. Xem xét chuyển nguồn sự thật quan trọng sang database transaction/outbox.

## 22. Metrics, logging và quan sát kết nối

Một số metric hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| **redis_exec_attempt_total** | Số lần ứng dụng cố gửi EXEC |
| **redis_exec_completed_total** | Số phản hồi EXEC đầy đủ đã nhận |
| **redis_exec_unknown_total** | Lần gửi không có kết quả xác định |
| **redis_exec_watch_abort_total** | Xung đột WATCH có phản hồi xác định |
| **redis_transaction_runtime_error_total** | EXEC trả kết quả lệnh lỗi |
| **redis_reconciliation_pending** | Operation đang chờ đối soát |
| **redis_reconciliation_age_seconds** | Tuổi của request UNKNOWN lâu nhất |
| **idempotency_duplicate_suppressed_total** | Số retry trùng đã được chặn |
| **redis_connection_reset_total** | Tần suất connection reset |
| **redis_failover_events_total** | Số sự kiện thay đổi primary |

Những metric này là **gợi ý tên metric phía ứng dụng**, không phải Redis tự cung cấp nguyên các tên đó.

Các lệnh Redis phục vụ quan sát hạ tầng:

~~~bash
redis-cli INFO clients
redis-cli INFO stats
redis-cli INFO replication
redis-cli INFO persistence
redis-cli SLOWLOG GET 10
~~~

**SLOWLOG không phải nhật ký lịch sử transaction hoàn chỉnh** và không chứng minh một EXEC không có trong SLOWLOG là chưa chạy. Không dùng MONITOR lâu dài trên production chỉ để tìm một request ID vì overhead và nguy cơ lộ dữ liệu.

Ghi log ở Java theo correlationId/operationId và stage gửi lệnh; nhưng **log “sending EXEC” không chứng minh EXEC đã được Redis xử lý**.

## 23. Bài thực hành Redis CLI

Tất cả bài tập chỉ dùng local/staging và prefix **lab:tx:**. Không thử với tiền thật, đơn hàng production hoặc Redis primary đang phục vụ khách hàng.

### Bài 1 — Chứng minh QUEUED chưa ghi

Mở hai terminal redis-cli kết nối cùng Redis.

Terminal A:

~~~redis
MULTI
INCRBY lab:tx:counter 10
~~~

Terminal B:

~~~redis
GET lab:tx:counter
~~~

Đảm bảo biết giá trị trước thí nghiệm. Quan sát Terminal B chưa thấy phần tăng 10. Terminal A gọi:

~~~redis
DISCARD
~~~

Kiểm tra lại: lệnh INCRBY đang QUEUED không được thực thi.

### Bài 2 — EXEC trả nhiều kết quả

~~~redis
MULTI
INCRBY lab:tx:orders 1
INCRBY lab:tx:events 1
EXEC
~~~

Ghi lại hai giá trị nhận trong reply. Giải thích vì sao QUEUED không phải các giá trị đếm thật.

### Bài 3 — WATCH conflict

Client A:

~~~redis
WATCH lab:tx:stock
GET lab:tx:stock
~~~

Client B thay đổi key bằng INCR/SET phù hợp kiểu nguồn. Client A tiếp tục MULTI, SET giá trị, EXEC. Kiểm tra kết quả abort do WATCH và viết lại quy trình đọc/tính trên connection mới.

### Bài 4 — Runtime error không rollback

Trên Redis test, tạo một String và một List:

~~~redis
SET lab:tx:good 0
LPUSH lab:tx:bad item
MULTI
INCR lab:tx:good
INCR lab:tx:bad
INCR lab:tx:good
EXEC
~~~

Kiểm tra giá trị **lab:tx:good**. Vì sao một lệnh sai kiểu ở giữa không tự đảo ngược các lệnh khác?

### Bài 5 — Thử mất kết nối trước EXEC

Trong một client test có kiểm soát, sau khi nhận QUEUED thì đóng connection **mà chưa phát EXEC**. Kết nối lại và đọc counter. Giải thích vì sao queued commands đã bị bỏ khi connection cũ đóng.

### Bài 6 — Mất reply sau EXEC

Dùng proxy test có thể chặn phản hồi server sau khi EXEC được xử lý. Gửi transaction tăng counter rồi làm mất reply. Kiểm tra:

1. Java client nhận exception gì?
2. Counter có tăng không?
3. Nếu tự gửi lại INCRBY, điều gì xảy ra?
4. Trạng thái ứng dụng nên đặt SUCCESS, FAILED hay UNKNOWN trước đối soát?

### Bài 7 — Idempotency với operation ID

Thiết kế một endpoint nhận:

~~~json
{
  "operationId": "op-1001",
  "counterKey": "counter:{demo}:total",
  "increment": 1
}
~~~

Gửi cùng payload hai lần, có fault injection sau lần đầu. Kết quả mong muốn là counter chỉ tăng **một lần** theo operationId. Xác định marker, thời hạn dedup, rủi ro script runtime error và nơi lưu nguồn sự thật nếu nghiệp vụ quan trọng.

### Bài 8 — HTTP retry và Redis driver retry

Một client HTTP gửi yêu cầu rồi timeout. API tự retry 2 lần; Redis driver cũng có auto-reconnect. Hãy vẽ timeline và đánh dấu những trường hợp một operation có thể bị thực thi nhiều lần khi không có idempotency.

### Bài 9 — Redis Cluster

Giả sử MULTI dùng hai key **wallet:A** và **wallet:B** trên Cluster. Giải thích khả năng CROSSSLOT, thử thiết kế key có hash tag chung và nêu rủi ro hot slot khi đặt tất cả account vào một slot.

### Bài 10 — Chọn source of truth

Thiết kế một hệ thống điểm thưởng với database quan hệ và Redis cache. Viết luồng xử lý dùng unique operation ID, database transaction, outbox, Redis update idempotent, reconciliation và metric UNKNOWN. Giải thích vì sao MULTI/EXEC không đủ để đảm bảo một khoản điểm chỉ được ghi một lần xuyên cả Redis và database.

## 24. Câu hỏi tự đánh giá

1. Redis thực thi những lệnh đang QUEUED vào thời điểm nào?
2. Tại sao nhận QUEUED không có nghĩa counter đã tăng?
3. Nếu client chắc chắn chưa gửi EXEC, các lệnh queued sẽ ra sao khi connection đóng?
4. Nếu đã gửi EXEC rồi timeout, vì sao không thể mặc định transaction thất bại?
5. TCP socket write hoàn thành có chứng minh Redis đã thực thi EXEC không?
6. Một phản hồi EXEC đầy đủ khác trạng thái durable trong database hoặc replica như thế nào?
7. Redis MULTI/EXEC có rollback mọi lệnh nếu một lệnh runtime báo WRONGTYPE không?
8. Queue-time error và runtime error trong EXEC khác nhau ra sao?
9. Khi WATCH conflict và EXEC trả nil, đó là trường hợp unknown hay đã biết abort?
10. WATCH có tự duy trì trên connection mới sau reconnect không?
11. Vì sao WATCH không loại bỏ sự bất định khi reply EXEC bị mất?
12. Lặp lại INCRBY, LPUSH hoặc XADD * có thể gây hậu quả gì?
13. Lặp lại SET value cố định có luôn hoàn toàn idempotent về TTL và workflow không?
14. Vì sao đọc counter sau timeout chưa chắc xác định được request nào đã tăng?
15. Operation ID phải được xử lý thế nào giữa các lần retry?
16. Vì sao GET marker riêng rồi retry nếu marker chưa có vẫn có race?
17. Lua script có rollback những lệnh đã thành công nếu một lệnh sau bị lỗi không?
18. Dấu vết dedup hết TTL ảnh hưởng đến một retry rất muộn như thế nào?
19. Khi nào cần database unique constraint và transactional outbox?
20. Vì sao Spring Data Redis cần giữ cùng connection cho WATCH/MULTI/EXEC?
21. Redis Cluster có ràng buộc gì khi transaction nhiều key?
22. WAIT/WAITAOF có giải quyết hoàn toàn EXEC_UNKNOWN không?
23. Vì sao hủy HTTP request hoặc Java Future không hủy chắc chắn EXEC trên server?
24. Runbook nên trả trạng thái gì khi không có bằng chứng transaction đã thành công hay thất bại?
25. Test fault injection phải kiểm tra chỉ HTTP response hay cả trạng thái dữ liệu và operation ID?

**Điểm cần nhớ:** Redis **MULTI/EXEC** cung cấp cách thực thi những lệnh đã QUEUED theo transaction, nhưng **mất kết nối sau khi cố gửi EXEC tạo ra kết quả bất định** nếu client không nhận phản hồi. **Timeout không phải rollback và retry không phải vô hại**. Hãy phân biệt rõ **chưa gửi EXEC**, **EXEC bị hủy có phản hồi**, **EXEC hoàn tất có reply** và **EXEC_UNKNOWN**; dùng **idempotency theo operation ID, đối soát, nguồn dữ liệu bền vững và fault injection** để tránh nhân đôi tác dụng phụ. Với Java, Redis Cluster hoặc hệ thống nhiều bước, việc bảo vệ connection, hash slot, replication và persistence cũng quan trọng như bản thân transaction.
