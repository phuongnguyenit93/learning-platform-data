# Hết thời gian chờ, gửi lại và kết quả chưa biết khi mạng có lỗi

Một học viên nhấn **Nộp bài**. Trình duyệt gửi yêu cầu tới máy chủ. Sau vài giây, màn hình hiện: “Hết thời gian chờ, vui lòng thử lại”. Học viên nhấn thêm lần nữa và hệ thống ghi nhận **hai lượt nộp**, dù người học chỉ muốn nộp một lần. Trong một tình huống khác, ứng dụng thanh toán hiển thị “Không có phản hồi”, nhưng tiền **đã được chuyển**. Những kết quả ấy không nhất thiết do TCP hỏng hay phép tính sai. Vấn đề là **bên gửi không biết chắc kết quả của một hành động ở bên nhận chỉ vì chưa nhận được phản hồi**.

Ba câu hỏi quan trọng của bài học:

1. **Timeout** chứng minh điều gì, và không chứng minh điều gì?
2. **Retry** một yêu cầu có giúp phục hồi hay lại tạo tác dụng phụ lần thứ hai?
3. Khi kết quả thực sự **chưa biết**, làm sao thiết kế giao thức, trạng thái dữ liệu và cách đối soát để hệ thống vẫn đúng?

Đây là chủ đề kết nối trực tiếp **mạng và Internet** với **logic thuật toán, trạng thái chương trình, đồng thời, cơ sở dữ liệu, giao dịch và hệ thống phân tán**. Trong mô-đun **COMPUTER_SCIENCE_FUNDAMENTALS**, ta không chỉ hỏi “packet có đi được không”, mà còn hỏi “**bất biến nghiệp vụ nào phải giữ ngay cả khi packet hoặc phản hồi bị mất?**”.

Một thông điệp xuyên suốt bài:

> **Không nhận được phản hồi không đồng nghĩa thao tác chưa thực hiện. Hãy phân biệt lỗi quan sát ở client với trạng thái có thẩm quyền của server.**

Ví dụ dùng Python 3, sơ đồ HTTP và SQL giả định. Khi một đoạn mã là **mô hình minh họa** chứ không phải implementation production, bài sẽ nói rõ. Những URL như `https://learn.example.org` chỉ là tên miền ví dụ.

Sau bài học, bạn có thể:

- Phân biệt **mất request**, **mất response**, **server chậm**, **server crash** và **client tự hết hạn**.
- Lập vết trạng thái **chưa gửi / đang chờ / thành công / thất bại xác định / chưa biết**.
- Hiểu ranh giới của **TCP ACK, HTTP response, transaction commit và acknowledgment của message broker**.
- Chọn chính sách **timeout, deadline, exponential backoff, jitter và retry budget** có giới hạn.
- Phân biệt **safe/idempotent HTTP methods** với **ngữ nghĩa idempotent do ứng dụng tự bảo đảm**.
- Xây dựng giao thức dùng **request ID, idempotency key, unique constraint, truy vấn đối soát**.
- Phát hiện các lỗi **double charge, lost update, duplicate job, retry storm, stale status** và **đồng bộ không đúng phạm vi**.
- Thiết kế kiểm thử có thể **chủ động làm rơi phản hồi sau commit** và kiểm tra bất biến cuối cùng.

## 1. Một yêu cầu đi qua nhiều tầng

Ta giả sử client gửi một HTTP request cập nhật tiến độ học tập:

~~~http
POST /api/lessons/CS-101/complete HTTP/1.1
Host: learn.example.org
Content-Type: application/json

{"learner_id":"L-42","attempt_id":"A-317"}
~~~

Nếu dùng HTTPS qua HTTP/1.1 hoặc HTTP/2 trên TCP, quá trình khái niệm:

~~~text
Client application
     |
     | tạo HTTP request
     v
HTTP client / TLS / TCP
     |
     | byte, TCP segment, IP packet, link frame
     v
Network / routers / proxy
     |
     v
Server TCP/TLS/HTTP stack
     |
     | parse, xác thực, gọi handler
     v
Application logic
     |
     | kiểm tra quyền, ghi kết quả
     v
Database transaction
     |
     | commit / abort
     v
HTTP response
     |
     | truyền về qua mạng
     v
Client đọc response
~~~

### 1.1. Mỗi tầng có một mốc “thành công” khác nhau

| Mốc | Điều có thể kết luận | Điều **không** tự suy ra |
| --- | --- | --- |
| Gọi hàm gửi trả về | Một số byte đã được API chấp nhận theo hợp đồng | Server đã nhận và xử lý |
| TCP peer gửi ACK | Byte được xác nhận ở tầng TCP theo cơ chế giao thức | Handler đã commit CSDL |
| TLS giải mã thành công | Dữ liệu hợp lệ theo kênh bảo vệ | Người học đủ quyền |
| HTTP handler bắt đầu | Yêu cầu tới logic ứng dụng | Xử lý hoàn tất |
| CSDL trả commit thành công cho server | Transaction đạt mốc commit theo bảo đảm DBMS | Client đã nhận response |
| Client nhận HTTP response | Client có bằng chứng về phản hồi ứng dụng | Mọi side effect bên ngoài giao dịch đã hoàn tất nếu API không cam kết |

**TCP reliability** và **business correctness** là hai hợp đồng riêng. TCP có thể phát lại segment để duy trì byte stream; không có quyền tự quyết định một lần chuyển tiền phải được thực hiện chính xác một lần.

### 1.2. Mất dữ liệu có thể xảy ra ở cả hai hướng

~~~text
REQUEST:
Client  -------------------------------> Server

RESPONSE:
Client  <------------------------------- Server
~~~

Nếu không có phản hồi, client chưa biết **mũi tên request bị đứt** hay **mũi tên response bị đứt**. Thậm chí cả hai đường truyền đều hoạt động nhưng server có thể **đang chờ lock/CSDL** lâu hơn thời hạn client chấp nhận.

### 1.3. Không phải mọi ứng dụng dùng cùng stack

HTTP/3 thường dùng QUIC trên UDP, không dùng TCP theo cách của HTTP/1.1. Giao thức RPC, queue hoặc WebSocket có cơ chế framing/trạng thái khác. Nhưng vấn đề **không nhận được xác nhận của tác dụng phụ** vẫn tồn tại.

### 1.4. Lỗi cục bộ và lỗi từ xa

Một lỗi xảy ra khi client chưa gửi được byte nào có thể có ý nghĩa khác với lỗi sau khi client **đã giao một phần hoặc toàn bộ dữ liệu cho stack mạng**. Tuy nhiên, với nhiều API cấp cao, client **không có bằng chứng đầy đủ** về điểm request thực sự đã đi tới. Không nên tự suy luận “có exception ở hàm send nghĩa là remote chưa chạy”.

## 2. Phân loại lỗi mạng và lỗi thực thi

Để chọn cách phục hồi, ta cần phân biệt **chuyện đã xảy ra** với **chuyện bên quan sát biết**.

### 2.1. Request chưa tới server

~~~text
Client ---- request ---- X             Server
          packet mất
~~~

Server không nhận được yêu cầu. Nếu có thể chứng minh điều này, gửi lại có thể là lần đầu server thực thi. Nhưng client thường **không thể phân biệt chắc** tình huống này với mất phản hồi sau khi server xử lý.

### 2.2. Server đã nhận, đang xử lý chậm

~~~text
Client ---- request -----------------> Server
       (timeout)                        |
       client ngừng chờ                  |
                                       +-- chờ lock/DB
                                       +-- tiếp tục xử lý
~~~

Timeout client không nhất thiết hủy handler. Server có thể tiếp tục công việc.

### 2.3. Server commit rồi phản hồi bị mất

~~~text
Client ---- request -----------------> Server
                                       |
                                       v
                                    DB COMMIT
                                       |
Client <---------- X ---- response ----+
        response bị mất
~~~

Đây là tình huống nguy hiểm nhất cho một phép ghi **không idempotent**. Client thấy timeout; server đã thay đổi trạng thái.

### 2.4. Server crash trước khi commit

Server có thể nhận request và tính toán nhưng crash **trước commit**. Nếu cập nhật chưa có hiệu lực bền vững, thử lại có thể cần thiết. Nhưng client không được mặc định crash xảy ra đúng mốc đó nếu chỉ có một timeout.

### 2.5. Server crash sau commit, trước response

Server có thể commit rồi crash khi tạo/gửi response. Khi server khởi động lại, kết quả ở CSDL vẫn còn nhưng client không có xác nhận. **Khởi động lại process** không có nghĩa tác dụng phụ trước đó tự bị rollback.

### 2.6. Proxy timeout trong khi backend vẫn chạy

~~~text
Client ------> Reverse proxy ------> Backend
                  |
                  +-- đợi quá giới hạn
                  |
Client <----- HTTP 504
                                    Backend vẫn có thể
                                    đang xử lý/commit
~~~

Một `504 Gateway Timeout` thường cho biết thành phần gateway/proxy **không nhận được phản hồi kịp thời** từ upstream theo hợp đồng của nó. Không chứng minh backend chưa thực hiện tác dụng phụ.

### 2.7. HTTP error có thể là kết quả xác định, nhưng phải hiểu hợp đồng

Một response `400 Bad Request` do server có thẩm quyền trả có thể có nghĩa request bị từ chối **trước khi ghi** theo thiết kế API. Nhưng chỉ nhìn mã `500` không thể kết luận “chưa có thay đổi”, vì server có thể phát sinh lỗi **sau** một tác dụng phụ hoặc trong bước tạo response.

**Phân loại lỗi theo hợp đồng ứng dụng**, không chỉ dựa vào khoảng mã HTTP.

## 3. Timeout là quan sát của bên chờ, không phải bản án về bên kia

**Timeout** là kết quả của việc một thực thể **đã chờ quá thời hạn được cấu hình** cho một sự kiện mong đợi. Nó thường diễn đạt:

> “Tôi không quan sát được điều kiện hoàn thành trong khoảng được cho phép.”

Nó **không** tự diễn đạt:

> “Thực thể bên kia chắc chắn chưa nhận yêu cầu và sẽ không bao giờ thực hiện nó.”

### 3.1. Một lịch cùng đầu vào, hai thực tế

Giả sử client chờ tối đa 2 giây.

~~~text
Tình huống A:
  t=0     gửi request
  t=0.1   request mất
  t=2.0   client timeout
  server  không nhận

Tình huống B:
  t=0     gửi request
  t=0.1   server nhận
  t=0.5   server commit
  t=0.6   response mất
  t=2.0   client timeout
  server  đã hoàn tất
~~~

Từ góc nhìn client chỉ thấy “không nhận được response sau 2 giây”, **hai lịch này không phân biệt được** bằng một thông báo timeout đơn thuần.

### 3.2. Thời gian chờ không làm quá khứ đổi trạng thái

Client quyết định **không đợi thêm** không làm cho những transaction đã commit trở lại trạng thái chưa commit.

### 3.3. Biết nhiều hơn nếu API cung cấp bằng chứng bổ sung

Một giao thức có thể cung cấp:

- Mã request ổn định.
- Xác nhận “đã tiếp nhận”.
- Endpoint tra cứu trạng thái.
- Bản ghi bền vững.
- Idempotent retry.

Các tín hiệu này **giảm độ không chắc chắn**; bản thân timeout **không cung cấp chúng**.

### 3.4. Một kết luận mô hình phân tán

Khi độ trễ mạng không có giới hạn chắc chắn, việc chưa nhận thông điệp tại thời điểm \(t\) có thể do **đối phương lỗi**, hoặc chỉ do **thông điệp rất chậm**. Timeout là một **cơ chế nghi ngờ và ra quyết định vận hành**, không phải bằng chứng logic tuyệt đối rằng remote không còn xử lý.

## 4. Những loại timeout thường bị gọi chung một tên

Một HTTP client có thể có nhiều thời hạn cho từng giai đoạn.

| Loại | Đo/chặn giai đoạn nào? | Ví dụ |
| --- | --- | --- |
| DNS resolution timeout | Đợi kết quả phân giải tên | Resolver không trả kịp |
| Connect timeout | Thiết lập kết nối vận chuyển | Không kết nối được IP:port trong hạn |
| TLS handshake timeout | Hoàn thành thương lượng bảo mật | Server/đường mạng chậm handshake |
| Write/send timeout | Gửi byte theo API | Socket không thể nhận thêm dữ liệu kịp |
| Read/response timeout | Đợi byte/response từ peer | Backend chưa trả header/body |
| Idle timeout | Không có hoạt động trong một khoảng | Kết nối nhàn rỗi bị đóng |
| Request timeout | Giới hạn cho một request theo client/gateway | Tổng một phần hoặc toàn request |
| Overall deadline | Hạn chót của toàn thao tác logic | Có retry nhưng không vượt ngân sách |
| Server processing timeout | Hạn xử lý phía server | Handler bị giới hạn nội bộ |
| Database statement/lock timeout | Hạn cho SQL/đợi khóa | Transaction tranh chấp |

Các tên cụ thể của thư viện có thể không trùng bảng. Có client định nghĩa **read timeout là độ dài khoảng không có byte mới**, không phải tổng thời gian tải body; có client có **total timeout**. Không được lấy tên biến `timeout=5` và suy ra nó luôn bao trùm **DNS + connect + TLS + đọc toàn body** trên mọi thư viện.

### 4.1. Connect timeout

Một lỗi trong lúc kết nối có thể xảy ra trước khi ứng dụng gửi HTTP request. Với **một kết nối TCP mới** và một API đã xác nhận chưa gửi request ở tầng ứng dụng, trạng thái tác dụng phụ của request đó rõ hơn. Nhưng với thư viện có connection pooling, proxy, retry tự động hoặc kết nối tái sử dụng, cần kiểm tra **điều kiện và bảo đảm của API cụ thể**.

### 4.2. Write timeout

Gửi request body lớn có thể phải ghi theo nhiều lần. Một write timeout giữa chừng không chứng minh remote chưa thấy **prefix của body**. Nếu server xử lý theo luồng, nó có thể đã bắt đầu công việc; hệ thống cần định nghĩa khi nào **chấp nhận request hoàn chỉnh** và khi nào tạo side effect.

### 4.3. Read timeout

Một read timeout xảy ra **sau khi client đã gửi request** là trường hợp có thể có side effect **chưa biết**. Đặc biệt nguy hiểm cho thao tác tạo đơn hàng, chuyển tiền và nộp bài.

### 4.4. Idle timeout

Một kết nối keep-alive bị đóng do nhàn rỗi **không tự có nghĩa request đang được xử lý đã thất bại**. Với connection pool, client cần biết lỗi xảy ra **trước hay sau khi gửi request mới**.

### 4.5. Timeout của proxy và server có thể khác nhau

~~~text
Client deadline:     5 giây
Proxy upstream:      3 giây
Server handler:     10 giây
DB statement:        8 giây
~~~

Các số chỉ là cấu hình minh họa. Nếu proxy trả `504` ở giây thứ 3, server có thể vẫn xử lý tới giây thứ 10 trừ khi có **cơ chế lan truyền hủy** mà server thực sự tôn trọng.

### 4.6. Timeout và deadline khác nhau

- **Timeout:** khoảng thời gian cho một pha hoặc một lần đợi, ví dụ “chờ tối đa 2 giây kể từ bây giờ”.
- **Deadline:** mốc hạn chót của một hành động logic, ví dụ “phải hoàn tất trước thời điểm monotonic T”.

Trong hệ thống nhiều retry, **deadline tổng** ngăn mỗi lần thử tự lấy lại toàn bộ ngân sách làm thời gian chờ kéo dài vô hạn.

## 5. Trạng thái của một yêu cầu: cần có UNKNOWN

Nhiều chương trình sai vì trạng thái chỉ có hai giá trị:

~~~text
SUCCESS
FAILED
~~~

Nhưng khi có lỗi mạng, client có thể không biết remote đã xử lý chưa. Mô hình trạng thái hợp lý hơn:

~~~text
         +-----------+
         | NOT_SENT  |
         +-----+-----+
               |
               | bắt đầu gửi
               v
         +-----------+
         |  PENDING  |
         +-----+-----+
               |
       +-------+----------+----------------+
       |                  |                |
  response xác nhận   từ chối rõ    timeout / connection lost
       |                  |                |
       v                  v                v
  +-----------+     +------------+    +-----------+
  | CONFIRMED |     | REJECTED   |    |  UNKNOWN  |
  +-----------+     +------------+    +-----+-----+
                                          |
                                 tra cứu / retry an toàn
                                          |
                                          v
                                xác định trạng thái thực
~~~

### 5.1. UNKNOWN không phải FAILED

`UNKNOWN` nghĩa là **chưa có bằng chứng đủ mạnh về kết quả cuối**. UI không nên diễn đạt như “bạn chưa nộp bài” nếu có khả năng đã commit.

### 5.2. UNKNOWN cũng không phải SUCCESS

Không nên thông báo “đã thanh toán” chỉ vì đã gửi request. Cần **xác nhận có thẩm quyền** từ dịch vụ hoặc trạng thái giao dịch.

### 5.3. Sự thật phía server có thể rõ hơn phía client

~~~text
Client state: UNKNOWN
Server state: COMMITTED
Database state: row already exists
~~~

Ba dòng không mâu thuẫn. `UNKNOWN` mô tả **tri thức của client**, không mô tả **sự thật duy nhất của hệ thống**.

### 5.4. Trạng thái mô hình khác mã HTTP

Một response `202 Accepted` thường diễn đạt yêu cầu được chấp nhận **để xử lý**, không có nghĩa công việc đã hoàn tất. API có thể trả `202` cùng `operation_id` và một URL trạng thái, ví dụ `GET /operations/{id}`.

Không nên gộp `202` vào `CONFIRMED_COMMITTED` nếu nghiệp vụ vẫn đang chạy.

### 5.5. Đã bị hủy đợi vẫn có thể UNKNOWN

Ngay cả khi client đã đóng socket hoặc hủy coroutine, server có thể tiếp tục. Một trạng thái `CANCELLED_LOCALLY` có thể vẫn cần kết quả nghiệp vụ **UNKNOWN** cho tới khi đối soát.

## 6. Ma trận kết quả thực tế và điều client quan sát

Giả sử thao tác là “tạo một submission”. Ta phân biệt:

| Thực tế phía server | Điều client thấy | Kết luận an toàn |
| --- | --- | --- |
| Chưa nhận request | Timeout | Có thể gửi lại với cùng ID |
| Nhận, chưa commit | Timeout | **UNKNOWN**; không biết có commit sau đó |
| Commit thành công | Nhận response xác nhận đúng | Theo hợp đồng, có bằng chứng hoàn tất |
| Commit thành công | Response mất, timeout | **UNKNOWN** từ client |
| Transaction rollback | Nhận lỗi xác định theo hợp đồng | Có bằng chứng thất bại của lần thử |
| Server crash trước commit | Connection reset | Tùy bằng chứng và transaction; chưa nên khẳng định tổng thể |
| Server crash sau commit | Connection reset | **UNKNOWN** từ client |
| Proxy trả `504` | HTTP response lỗi | Upstream có thể đã làm side effect |

### 6.1. “Lần thử thất bại” và “nghiệp vụ thất bại” là hai mệnh đề

Một **attempt truyền thông** có thể thất bại trong khi **operation nghiệp vụ** thành công. Nếu retry tạo một operation mới thay vì xác định lại operation cũ, client có thể vô tình **yêu cầu thực thi hai lần**.

### 6.2. Đơn vị cần nhận diện là logical operation

Ví dụ:

~~~text
Logical operation: "nộp attempt A-317"
    |
    +-- Network attempt #1: timeout
    |
    +-- Network attempt #2: timeout
    |
    +-- Network attempt #3: nhận lại kết quả
~~~

Ba network attempts phải được hiểu là **ba lần truyền cho cùng một operation**, không phải ba lần nộp bài mới, nếu giao thức/idempotency được thiết kế đúng.

### 6.3. Không được tự suy result từ thời gian đã trôi

Ngay cả 30 giây không có response cũng không chứng minh “chưa commit”. Nó chỉ có thể làm **khả năng xảy ra một số tình huống** thay đổi theo quan sát vận hành. Cần dựa vào trạng thái nguồn có thẩm quyền.

## 7. Gửi lại là gì và khi nào nên gửi?

**Retry** là cố thực hiện lại một hành động sau khi lần thử trước không nhận được kết quả như mong muốn. Retry có thể cải thiện độ sẵn sàng khi lỗi là **tạm thời**:

- Một packet mất hoặc kết nối bị reset.
- Server/queue tạm thời quá tải.
- DNS hoặc kết nối gặp lỗi thoáng qua.
- Transaction bị xung đột/serialization failure và hợp đồng cho phép chạy lại.

Nhưng retry không tự sửa những lỗi **có tính cấu hình hoặc logic vĩnh viễn**:

- Request sai schema.
- Sai quyền truy cập.
- Tên tài nguyên không tồn tại.
- Chữ ký/token không hợp lệ.
- Dữ liệu vi phạm ràng buộc nghiệp vụ không có cơ chế xử lý lại.

### 7.1. Retry tạo một lịch thực thi mới

~~~text
Request #1: client gửi --------> server xử lý
Client đợi ---> timeout
Request #2: client gửi --------> server xử lý lại?
~~~

Nếu lần #1 chưa dừng, request #2 có thể **chồng lấn** với lần #1. Đây là một lỗi **đồng thời** chứ không đơn giản là gửi lại sau khi tác vụ cũ đã hoàn toàn kết thúc.

### 7.2. Hai cách “gửi lại” khác nhau

- **TCP retransmission:** giao thức TCP khôi phục những byte chưa được xác nhận trong cùng byte stream theo hợp đồng của TCP.
- **Application retry:** ứng dụng hoặc HTTP client khởi tạo **một lần request mới**, có thể trên kết nối khác.

TCP retransmission đúng không tự khiến HTTP handler chạy hai lần vì mỗi segment được retransmit; TCP xử lý trùng ở phạm vi byte stream. Nhưng **application retry** có thể khiến hai HTTP request hợp lệ **cùng được xử lý**, nếu không có chính sách chặn trùng.

### 7.3. Retry không phải “cứ thấy timeout là POST lại”

Trước khi retry, hỏi:

1. Lỗi này có thể tạm thời không?
2. Hành động có **idempotent** hoặc có cơ chế deduplication không?
3. Có còn **ngân sách thời gian và số lần thử** không?
4. Server có yêu cầu chờ theo `Retry-After` hoặc phản hồi quá tải không?
5. Nếu lần trước đã commit, hành động gửi lại có thể gây gì?

### 7.4. Đừng che lỗi cấu hình bằng retry vô tận

Một token hết quyền sẽ không tự hợp lệ chỉ vì client thử 1.000 lần. Retry liên tục có thể làm tăng tải, tiêu hao quota và khiến hệ thống khó quan sát nguyên nhân.

## 8. Tính idempotent: gửi lại mà không nhân đôi tác dụng

Một thao tác \(f\) là **idempotent theo trạng thái được quan sát** khi thực hiện nhiều lần tạo cùng tác dụng cuối như một lần:

\[
f(f(S))=f(S).
\]

### 8.1. Một ví dụ idempotent

~~~text
set lesson.completed = true
set lesson.completed = true
=> completed vẫn là true
~~~

Nếu hợp đồng chỉ quan tâm trạng thái Boolean cuối, thực hiện hai lần cho cùng tài nguyên không làm nó thành “hoàn thành hai lần”.

### 8.2. Một ví dụ không idempotent

~~~text
lessons_completed += 1
lessons_completed += 1
=> bộ đếm tăng hai lần
~~~

Nếu người học chỉ hoàn thành một bài, retry có thể làm sai bộ đếm.

### 8.3. Tính idempotent phải xác định phạm vi

Một lệnh đặt `completed=true` có thể idempotent đối với **giá trị Boolean**, nhưng nếu implementation mỗi lần còn:

- Gửi một email.
- Tăng điểm thưởng.
- Tạo lịch sử sự kiện mới.
- Phát webhook.

thì **toàn bộ side effect nghiệp vụ** chưa chắc idempotent. Không được chỉ nhìn kết quả của một cột trong CSDL.

### 8.4. Idempotency không đồng nghĩa chỉ chạy mã một lần

Server có thể **nhận cùng request nhiều lần**, thậm chí thực thi phần parse/xác thực nhiều lần, nhưng bảo đảm side effect có ý nghĩa chỉ phát sinh **theo hợp đồng đã định**. “Exactly once” ở phạm vi nghiệp vụ thường đạt nhờ nhận diện/khử trùng, không phải vì mạng không bao giờ giao trùng.

### 8.5. Idempotency và commutativity khác nhau

Hai thao tác idempotent không nhất thiết **giao hoán**:

~~~text
set status = "OPEN"
set status = "CLOSED"
~~~

Mỗi thao tác tự lặp lại thì ổn, nhưng đổi thứ tự hai thao tác cho **kết quả cuối khác**. Nếu ứng dụng nhiều người sửa trạng thái, còn cần **ordering, version hoặc concurrency control**.

## 9. HTTP method và khả năng retry

HTTP có các khái niệm **safe** và **idempotent** về ngữ nghĩa phương thức. Cần phân biệt chúng với cách một API cụ thể được triển khai.

| Method | Safe theo ý nghĩa HTTP chuẩn? | Idempotent theo ý nghĩa method? | Lưu ý khi retry |
| --- | --- | --- | --- |
| `GET` | Có | Có | Không thiết kế GET để tạo side effect nghiệp vụ yêu cầu thay đổi trạng thái |
| `HEAD` | Có | Có | Tương tự GET nhưng không trả response body theo quy tắc |
| `OPTIONS` | Có | Có | Hỏi khả năng/giao tiếp tùy ngữ cảnh |
| `PUT` | Không | Có | Gán/thay trạng thái tài nguyên theo hợp đồng; side effect phụ vẫn cần xét |
| `DELETE` | Không | Có | Xóa cùng tài nguyên lặp lại vẫn cùng hiệu ứng mong muốn; status từng lần có thể khác |
| `POST` | Không mặc định | Không mặc định | Thường cần operation ID/idempotency key khi có tác dụng phụ |
| `PATCH` | Không mặc định | Không mặc định | Có thể idempotent nếu định dạng/thao tác cụ thể được thiết kế như vậy |

### 9.1. Safe không có nghĩa “không phát sinh tác động vật lý nào”

`GET` có thể làm server ghi access log, tăng metric hoặc cache, nhưng các side effect ấy **không phải hành động nghiệp vụ do client yêu cầu** theo ý nghĩa safe method. Không nên tạo API `GET /transfer?amount=100` thực hiện chuyển tiền rồi nói “GET vốn safe nên retry thoải mái”.

### 9.2. Idempotent method không yêu cầu mọi response giống nhau

Ví dụ `DELETE /files/42` lần đầu có thể trả `204`, lần sau trả `404` theo thiết kế. Nếu tài nguyên cuối cùng đều **không còn**, ngữ nghĩa xóa vẫn có thể idempotent; response status không bắt buộc lặp lại y hệt.

### 9.3. POST có thể được thiết kế idempotent

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Idempotency-Key: op-A-317
Content-Type: application/json

{"attempt_id":"A-317","answers":["A","C"]}
~~~

Header và giá trị là **ví dụ hợp đồng API**, không có nghĩa mọi server HTTP tự động chống trùng khi nhận header này. Server phải **lưu dấu, xác minh payload, kiểm soát cạnh tranh và tái trả kết quả** theo thiết kế.

### 9.4. PATCH phụ thuộc phép cập nhật

Hai kiểu:

~~~text
PATCH: set completed = true         (có thể idempotent)
PATCH: increment completed_count    (không idempotent)
~~~

Không thể chỉ dựa vào tên `PATCH` mà quyết định retry.

### 9.5. “Có thể retry” còn phụ thuộc lỗi và deadline

Một GET có thể idempotent nhưng retry 100 lần khi server quá tải là **hành vi vận hành không tốt**. Ngược lại, một POST có thể retry an toàn khi API bảo đảm idempotency key và còn thời hạn phù hợp. **Tính idempotent là điều kiện về đúng đắn, không phải toàn bộ chính sách retry**.

## 10. Idempotency key và định danh thao tác

Một **idempotency key** là định danh do client/giao thức dùng để báo: “Những lần truyền này thuộc về **cùng một hành động logic**”.

~~~text
Logical operation: submit attempt A-317
  Idempotency-Key: k-317
      |
      +---- HTTP attempt #1 -> timeout
      |
      +---- HTTP attempt #2 -> same key, same meaning
      |
      +---- HTTP attempt #3 -> same key, same meaning
~~~

Server cần nhận diện cả ba lần truyền như **cùng một yêu cầu có nghĩa**, thay vì tạo ba lượt nộp.

### 10.1. Tạo key tại đúng thời điểm

Key nên được tạo **một lần khi người dùng quyết định bắt đầu logical operation**, rồi được giữ ổn định trong những lần retry. Không nên tạo UUID mới **cho mỗi retry** nếu mục tiêu là khử trùng:

~~~python
import uuid

# Một ID cho logical operation, không đổi trong vòng retry.
operation_id = str(uuid.uuid4())

for attempt_number in range(1, 4):
    # Mã HTTP thực sẽ gắn cùng operation_id ở mọi lần thử.
    print(attempt_number, operation_id)
~~~

Mã chỉ minh họa tạo ID; nó **không gửi HTTP**. Ứng dụng thực cần lưu key trong bộ nhớ/trạng thái thích hợp nếu muốn phục hồi sau reload hoặc restart của client.

### 10.2. Định danh không phải bí mật

Một UUID ngẫu nhiên có xác suất trùng rất thấp khi dùng đúng, nhưng **không phải cơ chế xác thực hoặc phân quyền**. Server vẫn phải kiểm tra danh tính người dùng, quyền nộp bài và quyền tra cứu `operation_id`.

Không dùng “biết operation ID” như bằng chứng mặc định rằng người gọi có quyền xem kết quả riêng tư.

### 10.3. Scope của key

Một key có thể được định nghĩa trong phạm vi:

\[
(\text{tenant},\text{user},\text{operation type},\text{key})
\]

hoặc một ranh giới khác do API quy định.

Nếu chỉ lưu key trần mà không xét người dùng/tenant, hai khách hàng vô tình dùng cùng key có thể bị xử lý nhầm hoặc có nguy cơ lộ phản hồi của nhau.

### 10.4. Cùng key mà khác payload

Ví dụ:

~~~text
POST #1:
  key = k-317
  answers = ["A", "C"]

POST #2:
  key = k-317
  answers = ["B", "D"]
~~~

Server không được im lặng coi request thứ hai là một operation mới **hoặc** lén trả response cũ mà không kiểm tra mâu thuẫn. Một chính sách phổ biến:

1. Tính **fingerprint của payload có ý nghĩa** và ngữ cảnh endpoint.
2. Nếu key chưa có, ghi nhận operation.
3. Nếu key đã có và fingerprint khớp, trả/truy vấn kết quả cùng operation.
4. Nếu key đã có nhưng fingerprint khác, trả **conflict** theo hợp đồng, ví dụ HTTP `409 Conflict`.

Không có một cách canonicalize JSON chung áp dụng cho mọi API; fingerprint phải định nghĩa **những trường nào có ý nghĩa, kiểu dữ liệu và quy tắc chuẩn hóa**.

### 10.5. Response cache không thay cho trạng thái bền vững

Server có thể lưu **mã HTTP, response body và operation state** để replay. Nhưng nếu chỉ cache response trong RAM một worker, request retry sang **worker khác** có thể không tìm thấy. Những thao tác quan trọng cần nguồn lưu có thẩm quyền và đồng bộ đúng.

### 10.6. Vòng đời key và thời hạn giữ

Không thể giữ vô hạn mọi key mà không tính dung lượng. API cần công bố:

- Key được giữ trong bao lâu.
- Sau thời hạn ấy, retry có còn được bảo vệ khỏi tạo tác dụng phụ mới không.
- Client cần lưu operation ID lâu bao nhiêu.
- Có endpoint đối soát theo ID nghiệp vụ dài hạn không.

Nếu key hết hạn trong khi client vẫn retry hoặc message cũ có thể giao lại, việc khử trùng có thể **mất hiệu lực**. Với nghiệp vụ tài chính/ghi điểm, thường cần **định danh nghiệp vụ bền vững** và constraint ngoài TTL của cache tạm.

## 11. State machine phía server cho một operation

Một giao thức chống trùng cần định nghĩa **trạng thái phía server**, không chỉ thêm header.

~~~text
                  +----------+
                  | ABSENT   |
                  +----+-----+
                       |
                       | nhận key và tạo record hợp lệ
                       v
                  +----------+
                  | PENDING  |
                  +----+-----+
                       |
            +----------+-----------+
            |                      |
            v                      v
      +-----------+          +-----------+
      | COMPLETED |          | REJECTED  |
      +-----------+          +-----------+

Khi lỗi retry được:
  PENDING -> PENDING (đổi worker/lease)
Hoặc:
  PENDING -> FAILED_RETRYABLE -> PENDING
~~~

### 11.1. ABSENT

Chưa có record cho key **trong phạm vi tra cứu**. Điều này không luôn chứng minh operation chưa từng tồn tại: key có thể **đã bị xóa theo retention**, hoặc replica đang xem dữ liệu cũ. Với nghiệp vụ quan trọng, cần định nghĩa nơi tra cứu có thẩm quyền và thời gian giữ.

### 11.2. PENDING

Server đã ghi nhận operation và có thể đang xử lý. Một lần retry cùng key không nên tự tạo một bản ghi nghiệp vụ mới. Server có thể:

- Trả một response “đang xử lý”, ví dụ `202`.
- Đợi một khoảng có giới hạn cho operation cũ hoàn thành.
- Chỉ dẫn client tra cứu `GET /operations/{id}`.

Chọn hành vi nào là **hợp đồng ứng dụng**, không phải mặc định của HTTP.

### 11.3. COMPLETED

Đã đạt mốc hoàn thành **được API định nghĩa**. Ví dụ, nộp bài được lưu bền vững trong CSDL. Retry cùng key cần trả **cùng kết quả có nghĩa**, không thực hiện lại side effect.

Nếu kết quả có thể thay đổi do cập nhật sau đó, API cần phân biệt **receipt của lần submit** với **trạng thái hiện tại**.

### 11.4. REJECTED

Một yêu cầu có thể bị từ chối vĩnh viễn vì sai quyền, vi phạm nghiệp vụ hoặc payload không hợp lệ. Cần định nghĩa liệu rejection có **được ghi lại cho key** hay không, và các lớp lỗi nào không được cache. Quyết định này ảnh hưởng khả năng retry sau khi sửa lỗi.

### 11.5. FAILED_RETRYABLE

Một operation có thể thất bại trong giai đoạn xử lý do lỗi tạm thời và được phép chạy lại. Nhưng khi một bước ngoài hệ thống **có thể đã thực hiện**, không thể chỉ đặt lại `PENDING` rồi lặp toàn bộ workflow mà không biết có side effect trùng hay không.

### 11.6. Trạng thái PENDING bị kẹt

Nếu worker crash sau khi ghi `PENDING`, record có thể tồn tại mãi nếu không có cơ chế phục hồi. Cần một trong những chính sách:

- Lease có hạn và cơ chế nhận lại công việc.
- Truy vấn queue/job có thẩm quyền.
- Chuyển trạng thái có kiểm tra version.
- Reconciliation của các operation lâu chưa hoàn tất.

Không chỉ dùng `status = "PENDING"` như một lời hứa nó chắc chắn đang được xử lý.

## 12. Chống trùng phải đúng khi có nhiều request đến đồng thời

Sai lầm phổ biến:

~~~python
# GIẢ MÃ không an toàn khi nhiều worker gọi đồng thời.
if not repository.exists(idempotency_key):
    perform_side_effect()
    repository.save_result(idempotency_key)
~~~

Hai worker có thể **cùng thấy key chưa tồn tại** rồi cả hai thực hiện side effect trước khi ai lưu kết quả.

### 12.1. Vết thực thi gây trùng

~~~text
Worker A                     Worker B
--------                     --------
SELECT key -> absent
                             SELECT key -> absent
perform side effect A
                             perform side effect B
INSERT key
                             INSERT key -> conflict
~~~

Constraint phát hiện trùng **sau side effect** không đủ nếu side effect đã xảy ra trước lần insert.

### 12.2. Ràng buộc duy nhất ở nguồn có thẩm quyền

Một bảng logic:

~~~sql
CREATE TABLE operations (
    tenant_id        VARCHAR(100) NOT NULL,
    operation_key    VARCHAR(100) NOT NULL,
    payload_hash     VARCHAR(128) NOT NULL,
    state            VARCHAR(40) NOT NULL,
    result_reference VARCHAR(100),
    PRIMARY KEY (tenant_id, operation_key)
);
~~~

Đây là **lược đồ minh họa**, chưa bao gồm thời gian, lock/lease, bảo mật và quy tắc TTL. Unique constraint làm rõ: trong một transaction, **không thể commit hai row cùng cặp khóa** theo bảo đảm của DBMS.

### 12.3. Tạo record bằng thao tác được đồng bộ

Hợp đồng xử lý:

1. Xác thực quyền và kiểm tra payload cơ bản.
2. Thử tạo operation record với unique key **theo transaction/primitive atomic của DBMS**.
3. Nếu tạo thành công, request này có quyền điều phối công việc theo chính sách.
4. Nếu key đã tồn tại, kiểm tra fingerprint và trạng thái, **không làm side effect mới**.
5. Nếu crash/timeout giữa các bước, có cơ chế recovery.

**Điểm tranh chấp cần được DBMS giải quyết**, không phụ thuộc việc 2 request có đến cùng process.

### 12.4. Phân biệt “claim operation” với “hoàn tất”

Ghi row `PENDING` chỉ cho biết một worker/transaction **đã claim logical operation**. Nó không chứng minh side effect đã được commit. Vì thế không nên lập tức trả “đã nộp bài hoàn tất” ngay sau khi chỉ ghi `PENDING`.

### 12.5. Giao dịch với dữ liệu nghiệp vụ

Nếu side effect là ghi cùng CSDL, một mẫu mạnh là bảo đảm:

- **Kết quả nghiệp vụ**.
- **Trạng thái operation**.
- **Tham chiếu response/receipt**.

được chuyển trạng thái **trong transaction thích hợp** để không có tình huống một phần được commit còn phần kia mất.

### 12.6. Mẫu SQL phác thảo

~~~sql
-- GIẢ MÃ giao dịch, không phải cú pháp chạy nguyên khối
-- trên mọi DBMS.
BEGIN;

-- Claim operation với unique constraint. Nếu đã tồn tại:
-- đọc trạng thái/fingerprint và xử lý replay/conflict.

-- Sau khi đã xác định quyền xử lý:
INSERT INTO submissions (attempt_id, learner_id, state)
VALUES (:attempt_id, :learner_id, 'SUBMITTED');

UPDATE operations
SET state = 'COMPLETED',
    result_reference = :attempt_id
WHERE tenant_id = :tenant_id
  AND operation_key = :operation_key;

COMMIT;
~~~

Trong thiết kế thật, phải xử lý **duplicate attempt ID, isolation, transaction abort, quyền, constraint và race giữa claim với completion**. Đoạn mô tả chỉ diễn đạt mục tiêu **commit nguyên tử trong một CSDL**.

### 12.7. Nếu side effect ở dịch vụ khác?

Một transaction DB cục bộ không tự bao trùm:

- Gửi email qua nhà cung cấp ngoài.
- Gọi API thanh toán.
- Phát sự kiện tới một broker độc lập.

Khi đó cần **idempotency ở dịch vụ đích**, outbox/inbox, state machine phục hồi hoặc protocol phối hợp phù hợp. Không được tuyên bố “đã có BEGIN/COMMIT nên toàn bộ mạng exactly-once”.

### 12.8. Trường hợp người dùng gửi key khác cho cùng attempt

Nếu mỗi lần nhấn nút tạo một key khác nhưng cùng `attempt_id`, hệ thống vẫn cần **unique constraint trên attempt ID** hoặc ràng buộc nghiệp vụ tương đương. Idempotency key chỉ bao phủ **một cách nhận diện yêu cầu**, không thay thế mọi bất biến miền dữ liệu.

## 13. Kết quả có thẩm quyền và API đối soát

Khi client ở trạng thái `UNKNOWN`, cách tốt nhất thường là **truy vấn một nguồn xác định được kết quả nghiệp vụ**.

### 13.1. Một API gồm hai thao tác

~~~http
POST /submissions HTTP/1.1
Host: learn.example.org
Idempotency-Key: op-A-317
Content-Type: application/json

{"attempt_id":"A-317","answers":["A","C"]}
~~~

Sau đó:

~~~http
GET /operations/op-A-317 HTTP/1.1
Host: learn.example.org
Accept: application/json
~~~

Phản hồi giả định:

~~~json
{
  "operation_id": "op-A-317",
  "state": "COMPLETED",
  "result": {
    "attempt_id": "A-317",
    "submission_state": "SUBMITTED"
  }
}
~~~

Đây là **thiết kế minh họa**. Client thực phải có quyền truy cập, còn server cần kiểm tra quyền theo operation, có thể cần che thông tin riêng tư, định nghĩa TTL và cache policy.

### 13.2. Trạng thái PENDING không có nghĩa FAIL

~~~json
{
  "operation_id": "op-A-317",
  "state": "PENDING",
  "retry_after_seconds": 2
}
~~~

Client có thể **poll** trạng thái theo khoảng hợp lý. Polling quá nhanh cũng là một dạng tăng tải; hệ thống có thể dùng push/event notification nếu phù hợp.

### 13.3. Đọc từ replica có thể cũ

Nếu trạng thái được đọc từ một **read replica có độ trễ đồng bộ**, nó có thể chưa thấy row đã commit ở primary. Kết quả “không tìm thấy” hoặc “PENDING” từ replica chưa chắc phản ánh trạng thái mới nhất.

Với thao tác quan trọng, giao thức cần chỉ rõ:

- Endpoint tra cứu có độ nhất quán nào?
- Có read-your-writes/session consistency hay không?
- Khi nào một trạng thái được coi **final và có thẩm quyền**?
- Cách xử lý khi replica chậm?

### 13.4. Không thể đối soát bằng một request ID có thể tái sử dụng tùy ý

Key cần ràng buộc với **người dùng/tenant, operation type và payload có nghĩa**. Nếu hai yêu cầu khác nhau dùng cùng ID, hệ thống cần trả conflict hoặc một quyết định được định nghĩa, không trả kết quả của khách hàng khác.

### 13.5. Giữ receipt dài hơn bản ghi retry nếu cần

Đôi khi idempotency cache chỉ giữ trong một thời gian hạn chế, nhưng người dùng cần tra cứu **submission có thật** lâu dài. Khi đó dùng:

- Idempotency key cho việc **retry trong cửa sổ quy định**.
- `attempt_id`/business ID cho **trạng thái bền vững**.

Đây là hai mục đích gần nhau nhưng không nhất thiết là một trường dữ liệu duy nhất.

### 13.6. Đối soát khi upstream không có API trạng thái

Nếu một nhà cung cấp ngoài không hỗ trợ query/idempotency, client có thể buộc phải:

- Kiểm tra sao kê/receipt ngoài băng.
- Chờ báo cáo batch.
- Yêu cầu đối soát thủ công.

Không thể tạo ra bằng chứng “chưa thực hiện” từ một timeout **chỉ bằng cách lập thêm vòng lặp retry**.

## 14. Phân loại lỗi để quyết định có retry không

Một retry policy cần dựa trên **bản chất lỗi + ngữ nghĩa thao tác**, không chỉ mã số.

| Tình huống | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Lỗi DNS thoáng qua | Có thể | Tên/config đúng, còn deadline |
| TCP connect timeout | Có thể | Chưa gửi thao tác hoặc thao tác idempotent |
| Read timeout sau POST ghi | Không tự động | Cần idempotency/reconciliation |
| HTTP `408 Request Timeout` | Có thể | Xem hợp đồng, độ an toàn của operation |
| HTTP `429 Too Many Requests` | Có thể | Tôn trọng `Retry-After`/quota/backoff |
| HTTP `502/503/504` | Có thể | Nếu operation an toàn khi thực thi lại; upstream có thể đã xử lý |
| HTTP `400` do payload sai | Thường không | Sửa payload trước |
| HTTP `401/403` | Thường không | Xử lý auth/quyền, không spam request |
| HTTP `404` | Tùy API | Không mặc định “lỗi tạm thời” |
| Transaction serialization failure | Thường có thể | Retry **toàn transaction** phù hợp |
| Vi phạm unique constraint | Tùy ngữ nghĩa | Có thể là duplicate đã thành công, cần tra cứu |
| Client đã vượt deadline tổng | Không | Trả trạng thái thích hợp, đối soát nếu outcome unknown |

### 14.1. HTTP status không tự xóa side effect

Ngay cả khi proxy trả `503` hoặc `504`, upstream có thể đã xử lý. Một operation có side effect chỉ retry an toàn khi **hợp đồng chống trùng** được thiết kế.

### 14.2. Retry-After là tín hiệu điều phối

HTTP có header `Retry-After` trong một số tình huống, thường có thể biểu diễn:

- Số giây cần chờ, hoặc
- Một thời điểm HTTP-date theo giao thức.

Client cần parse đúng kiểu, áp dụng giới hạn hợp lý, tôn trọng deadline và không để thời gian chờ âm hoặc khổng lồ gây ứng dụng treo ngoài chính sách.

### 14.3. Không retry dữ liệu sai

Một endpoint `POST /submissions` trả lỗi “attempt đã đóng vĩnh viễn” không nên được gọi lại 10 lần tự động. Đây không phải lỗi mạng thoáng qua, dù phía client mong kết quả khác.

### 14.4. Retry authentication cần tránh lặp vô hạn

Một HTTP client có thể làm mới token khi được phép và sau đó gửi lại request theo chính sách. Nhưng nếu server **từ chối quyền nghiệp vụ**, việc tự refresh token rồi lặp mãi không giải quyết vấn đề; còn có thể gây tải hoặc lộ dữ liệu.

### 14.5. Phân loại theo khả năng xác định kết quả

Một hệ thống nên đánh dấu lỗi:

~~~text
DEFINITIVELY_NOT_APPLIED
APPLIED_AND_CONFIRMED
POSSIBLY_APPLIED
RETRYABLE_AFTER_BACKOFF
PERMANENT_REJECTION
~~~

Đây là **những nhãn logic** có thể kết hợp; ví dụ `POSSIBLY_APPLIED` cần idempotency trước khi retry. Không nên coi chúng là mã lỗi TCP/HTTP đã có sẵn.

## 15. Exponential backoff và jitter

Nếu nhiều client cùng timeout rồi gửi lại **ngay lập tức**, hệ thống đang quá tải càng bị đẩy thêm tải. **Backoff** giảm tần suất retry; **jitter** làm các client bớt đồng bộ thời điểm gửi.

### 15.1. Exponential backoff

Một công thức đơn giản:

\[
d_n=\min(d_{\max},d_0\,2^{n-1}),
\]

trong đó:

- \(d_0\): độ trễ cơ sở.
- \(d_{\max}\): trần.
- \(n\): thứ tự lần retry, bắt đầu từ 1.

Ví dụ \(d_0=0.2\) giây và trần 2 giây:

| Retry thứ | Delay theo công thức |
| ---: | ---: |
| 1 | 0.2 giây |
| 2 | 0.4 giây |
| 3 | 0.8 giây |
| 4 | 1.6 giây |
| 5 | 2.0 giây |
| 6 | 2.0 giây |

### 15.2. Vì sao cần jitter?

Nếu 10.000 client đều bị lỗi lúc 12:00 và dùng cùng delay chính xác 1 giây, chúng có thể cùng retry lúc 12:00:01, tạo **làn sóng tải mới**.

Một biến thể **full jitter**:

\[
d_n\sim\operatorname{Uniform}(0,\min(d_{\max},d_0\,2^{n-1})).
\]

Nghĩa là mỗi lần lấy một giá trị ngẫu nhiên trong khoảng tới trần exponential. Có các biến thể như equal/decorrelated jitter với tradeoff khác nhau. Không có một công thức duy nhất tối ưu cho mọi workload.

### 15.3. Ví dụ Python chỉ tính lịch retry

~~~python
import random


def full_jitter_delay(
    retry_number: int,
    base_seconds: float = 0.2,
    cap_seconds: float = 2.0,
    rng: random.Random | None = None,
) -> float:
    if retry_number < 1:
        raise ValueError("retry_number phải >= 1")
    if base_seconds <= 0 or cap_seconds <= 0:
        raise ValueError("delay phải dương")

    source = rng if rng is not None else random.Random()
    upper = min(cap_seconds, base_seconds * (2 ** (retry_number - 1)))
    return source.uniform(0.0, upper)


fixed_rng = random.Random(42)
delays = [
    full_jitter_delay(n, rng=fixed_rng)
    for n in range(1, 6)
]
assert all(0 <= d <= 2.0 for d in delays)
~~~

Ví dụ này không gửi request và chỉ minh họa **tính delay**, không phải retry policy đầy đủ. Với input số mũ quá lớn trong ứng dụng thật, nên giới hạn số lần retry/trần sớm để tránh tính toán vượt phạm vi cần thiết.

### 15.4. Max attempts và max elapsed time

Chính sách nên có:

- Tổng số lần thử tối đa.
- Deadline/tổng thời gian tối đa.
- Per-attempt timeout hợp lý.
- Phân loại lỗi được retry.
- Backoff/jitter.
- Ngữ nghĩa idempotency.

Không dùng một vòng `while True` mà không có điểm dừng cho request do người dùng khởi xướng.

### 15.5. Backoff không thay idempotency

Chờ 2 giây trước khi gửi lại có thể giúp giảm tải nhưng **không bảo đảm lần trước chưa commit**. Đúng đắn về tác dụng phụ phải do **API/DB/giao thức nghiệp vụ** bảo vệ.

## 16. Deadline tổng, ngân sách thời gian và thời gian monotonic

Một client có thể thử lại nhiều lần nhưng phải tôn trọng **deadline của logical operation**. Nếu mỗi attempt có 5 giây và được retry 5 lần, tổng thời gian có thể vượt xa yêu cầu UX “trả kết quả trong 8 giây”.

### 16.1. Quy tắc phân bổ ngân sách

Giả sử:

\[
D=8\ \text{giây}
\]

là tổng ngân sách. Với retry thứ \(i\), phần thời gian còn:

\[
R_i=D-(t_i-t_0).
\]

Per-attempt timeout nên không vượt \(R_i\), sau khi trừ phần dành cho cleanup/điều phối khi cần.

### 16.2. Đồng hồ monotonic

Trong chương trình, đo khoảng thời gian nên dùng **đồng hồ monotonic** theo API, chẳng hạn `time.monotonic()` ở Python, thay vì lấy chênh lệch của wall clock có thể bị điều chỉnh bởi người dùng hoặc dịch vụ đồng bộ thời gian.

~~~python
import time

started = time.monotonic()
deadline = started + 8.0

remaining = max(0.0, deadline - time.monotonic())
assert remaining >= 0.0
~~~

Không nên gửi **giá trị monotonic tuyệt đối** từ máy A sang máy B rồi coi đó là timestamp có cùng gốc; monotonic clock dùng tốt để **đo trong cùng môi trường đồng hồ**, nhưng có thể có gốc/thuộc tính khác nhau giữa máy.

### 16.3. Deadline propagation

Nếu một API server nhận request có ngân sách 8 giây rồi gọi ba dịch vụ, mỗi dịch vụ tự đặt 8 giây mới, request tổng có thể kéo dài quá ý muốn.

Nên truyền **ngân sách còn lại hoặc một deadline được diễn giải đúng** tới các call downstream:

~~~text
Client total deadline: 8 s
  |
  +-- Gateway consumed 0.3 s
  |
  +-- API consumed 0.5 s
  |
  +-- DB/API downstream receives remaining budget
  |
  +-- Response must still fit overall budget
~~~

Trong hệ phân tán, cần xét **clock skew**, transport delay và cơ chế deadline của RPC. Không giả định mọi máy có cùng giá trị `time.monotonic()`.

### 16.4. Deadline không bảo đảm server hủy chính xác

Client deadline hết có thể khiến client dừng chờ, nhưng downstream có thể **đã bắt đầu transaction**. Muốn giảm công việc thừa phải có **cancellation propagation** và code downstream hợp tác xử lý; muốn đảm bảo nghiệp vụ, vẫn cần **idempotency và đối soát**.

### 16.5. Retry trong thời gian còn lại

Nếu chỉ còn 80 ms mà backoff tối thiểu cần 200 ms, chính sách có thể **không retry nữa**. Cố chờ rồi thử dù chắc vượt deadline làm kết quả chậm và tốn tài nguyên.

### 16.6. Timeout không nên quá ngắn

Một timeout quá sát thời gian bình thường của dịch vụ có thể tạo **false timeout**, làm client gửi lại nhiều request thành công nhưng phản hồi hơi trễ. Thiết kế cần xem **phân phối độ trễ**, ví dụ các percentile phù hợp, cũng như các yếu tố mạng, tải và biến thiên.

Không có một giá trị 1, 3 hay 5 giây tối ưu cho mọi ứng dụng.

## 17. Một vòng retry có giới hạn: mô hình Python

Đoạn mã sau minh họa cấu trúc một **retry loop cho thao tác đã được xác nhận an toàn để retry**. Nó không tự khẳng định mọi HTTP POST đều idempotent; phần gọi `operation` phải có hợp đồng phù hợp.

~~~python
import random
import time
from collections.abc import Callable
from typing import TypeVar

T = TypeVar("T")


class TransientTransportError(Exception):
    """Lỗi giả định được phân loại là tạm thời."""


def call_with_retry(
    operation: Callable[[float], T],
    *,
    total_deadline_seconds: float = 8.0,
    per_attempt_cap_seconds: float = 2.0,
    max_attempts: int = 4,
    base_backoff_seconds: float = 0.2,
    max_backoff_seconds: float = 1.6,
) -> T:
    """Chỉ dùng cho operation an toàn khi bị gọi lại."""
    if (
        total_deadline_seconds <= 0
        or per_attempt_cap_seconds <= 0
        or max_attempts < 1
        or base_backoff_seconds <= 0
        or max_backoff_seconds <= 0
    ):
        raise ValueError("Tham số retry không hợp lệ")

    deadline = time.monotonic() + total_deadline_seconds
    rng = random.Random()

    for attempt in range(1, max_attempts + 1):
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise TimeoutError("Đã hết deadline tổng")

        request_timeout = min(per_attempt_cap_seconds, remaining)

        try:
            return operation(request_timeout)
        except TransientTransportError:
            if attempt == max_attempts:
                raise

            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Deadline tổng đã hết")

            # Full jitter; giới hạn số mũ vì attempt có hạn.
            upper = min(
                max_backoff_seconds,
                base_backoff_seconds * (2 ** (attempt - 1)),
            )
            delay = rng.uniform(0.0, upper)

            if delay >= remaining:
                raise TimeoutError("Không đủ thời gian để retry")
            time.sleep(delay)

    raise AssertionError("Đường đi không thể xảy ra")
~~~

### 17.1. Vì sao `operation` nhận timeout?

Per-attempt timeout phải giảm theo thời gian còn lại. Nếu callback bỏ qua tham số timeout và **block vô hạn**, vòng lặp bên ngoài **không thể tự cưỡng bức dừng** nó chỉ bằng cách kiểm tra deadline **sau khi callback trả về**.

Trong code production, HTTP client/DB driver cần thực sự hỗ trợ **timeout và cancellation** phù hợp. Với các hệ có nhiều pha connect/read/write, cần hiểu chính xác tham số timeout cấp vào thư viện.

### 17.2. Chỉ bắt những lỗi được phân loại đúng

Ví dụ bắt riêng `TransientTransportError`. Không nên:

~~~python
# Phản mẫu: bắt mọi exception rồi retry vô điều kiện.
try:
    perform_business_operation()
except Exception:
    retry_without_limit()
~~~

Lỗi lập trình (`TypeError`, vi phạm invariant), lỗi xác thực hoặc xung đột nghiệp vụ không được biến thành retry vô hạn.

### 17.3. Mã giả định an toàn, không phải một HTTP library

`TransientTransportError` là **kiểu lỗi do ví dụ định nghĩa**. Trong một thư viện thực, bạn cần chuyển các exception/status cụ thể sang phân loại thích hợp. Không thể lấy mọi `TimeoutError` và suy ra “được phép gửi lại POST”.

### 17.4. Thử trên một operation không có side effect

~~~python
attempts = 0


def simulated_read(timeout_seconds: float) -> str:
    global attempts
    assert timeout_seconds > 0
    attempts += 1
    if attempts < 3:
        raise TransientTransportError("Lỗi tạm thời mô phỏng")
    return "lesson-ready"


assert call_with_retry(simulated_read) == "lesson-ready"
assert attempts == 3
~~~

Đây là **mô phỏng**, không gửi lưu lượng mạng. Vì retry dùng random delay và đồng hồ thực, không nên dùng ví dụ làm một phép kiểm thử thời gian cực kỳ chính xác. Ở phần kiểm thử, ta sẽ tách clock/sleep để test deterministic hơn.

### 17.5. Callback thất bại khi đã có side effect

Nếu `operation` là “trừ tiền”, callback có thể thực hiện side effect rồi ném lỗi do **mất response**. Retry loop **không thể tự sửa** hành vi này; operation phải được thực hiện bằng **ID ổn định và giao thức idempotent**, hoặc chuyển sang **đối soát thay vì gửi lại**.

### 17.6. Deadline của loop không phải bảo đảm hard real-time

Khi scheduler tạm dừng process, timer và lời gọi `sleep` có thể trễ. Hệ điều hành, thư viện và I/O cần được tính tới khi muốn deadline nghiêm ngặt; loop trên chủ yếu giới hạn **quyết định retry**, không phải một chứng minh hard deadline.

## 18. Retry storm và khuếch đại tải

Retry là **một nguồn tải mới**. Nếu server đã quá tải, retry thiếu kiểm soát có thể tạo **vòng phản hồi dương**:

~~~text
Server chậm
   |
   v
Client timeout
   |
   v
Client retry đồng loạt
   |
   v
Số request tăng
   |
   v
Server càng chậm
   |
   +-------------------------> lặp lại
~~~

### 18.1. Một phép tính tải minh họa

Giả sử có 1.000 logical operations mới mỗi giây. Nếu mỗi operation trung bình tạo thêm \(r=1.5\) request retry, tổng attempt rate:

\[
\lambda_{\mathrm{attempts}}
=\lambda_{\mathrm{operations}}(1+r)
=1000(1+1.5)=2500\ \text{attempt/s}.
\]

Đây là phép tính kỳ vọng trung bình **theo giả thiết r được đo hoặc ước lượng**, không phải mọi request lúc nào cũng retry 1.5 lần. Nó cho thấy **throughput logical operations** và **attempt rate** là hai chỉ số khác nhau.

### 18.2. Nếu mỗi request được retry tối đa N lần

Một logical operation có thể tạo **tối đa \(N\) attempts** theo chính sách. Nếu có một vòng retry tại mỗi tầng, mức tăng có thể lớn hơn nhiều.

### 18.3. Hàng đợi cũng có thể bị khuếch đại

Ngay cả khi CSDL không ghi trùng nhờ unique constraint, server vẫn phải làm các công việc:

- TLS/HTTP parse.
- Authentication và validation.
- Tra cứu idempotency key.
- Truy vấn DB/caches.
- Phát response.

Vì vậy idempotency bảo vệ **tính đúng**, nhưng không tự giải quyết **capacity** khi client gửi lại quá nhiều.

### 18.4. Backpressure

Khi hệ thống bận, cần làm rõ lúc nào:

- Nhận thêm request.
- Đưa vào queue.
- Từ chối để client chờ.
- Giới hạn số hoạt động song song.

Một queue không giới hạn có thể khiến ứng dụng tích lũy bộ nhớ và tăng latency. **Backpressure** ngăn producer tạo công việc nhanh hơn consumer có thể xử lý bền vững.

### 18.5. Retry budget

Ngoài `max_attempts` theo từng operation, hệ thống có thể áp dụng **retry budget chung**, ví dụ giới hạn tỷ lệ retry trên tổng lưu lượng và số retry đang chờ.

Đây là chính sách **khả năng chịu tải**, giúp tránh một nhóm client lỗi tạo tải lấn át các yêu cầu mới.

## 19. Retry ở nhiều tầng: nhân cấp số lần thử

Một request trong hệ microservices có thể đi qua:

~~~text
Browser -> API gateway -> Service A -> Service B -> Database
~~~

Mỗi tầng có thể có retry tự động.

### 19.1. Nếu mỗi trong ba tầng có tối đa ba lần thử

Nếu **cả ba tầng đều retry độc lập** và mỗi attempt ở tầng trên gọi tới tầng dưới nhiều lần, trong trường hợp xấu theo cấu trúc:

\[
3\cdot3\cdot3=27
\]

lần gọi tới tầng sâu cho **một logical operation**.

Con số là **cận minh họa theo giả thiết ba tầng lồng nhau**; số thực phụ thuộc lỗi xảy ra ở đâu, caching, circuit breaker và thời hạn.

### 19.2. Chọn nơi retry phù hợp

Một nguyên tắc thiết kế là hạn chế retry ở những tầng có:

- **Đủ ngữ cảnh để biết tính idempotent** của operation.
- **Deadline tổng**.
- **Ngân sách số lần**.
- **Khả năng đối soát**.

Ví dụ gateway có thể retry kết nối read-only có điều kiện, còn thao tác thanh toán nên do tầng hiểu **business ID** quản lý.

### 19.3. Thư viện HTTP có thể retry ngầm

Một số client, proxy, service mesh hoặc SDK có thể retry theo cấu hình. Ứng dụng cần biết:

- Có tự retry transport lỗi không?
- Có retry POST không?
- Có truyền giữ nguyên idempotency key không?
- Có tạo request mới sau khi request trước đã tới upstream không?
- Retry có được tính chung deadline không?

Không được chỉ nhìn vòng retry của chính code ứng dụng rồi kết luận tổng số attempts tối đa.

### 19.4. Retry của database driver

Trong CSDL, một transaction abort vì xung đột có thể được phép thử lại **toàn transaction**. Nhưng nếu business logic trong transaction đã gọi API ngoài, lặp lại transaction có thể **gọi side effect lần hai**.

Cần tách các bước bền vững, outbox và idempotency thay vì đặt mọi thứ trong một callback được driver retry tùy ý.

## 20. Circuit breaker, bulkhead và kiểm soát tải

Khi một dependency liên tục lỗi, retry mãi có thể làm kiệt tài nguyên của cả hệ thống.

### 20.1. Circuit breaker

Một **circuit breaker** có thể dùng các trạng thái:

~~~text
CLOSED
  | cho phép request, đo lỗi
  v
OPEN
  | từ chối nhanh hoặc dùng fallback có kiểm soát
  v
HALF_OPEN
  | cho một số request thăm dò
  +---- thành công đủ -> CLOSED
  +---- thất bại -> OPEN
~~~

Tên trạng thái phản ánh **điều khiển đường gọi**, không phải trạng thái TCP connection.

### 20.2. Circuit breaker không tạo kết quả nghiệp vụ

Khi OPEN, circuit breaker có thể giúp tránh gọi dependency đang lỗi. Nhưng trả lỗi nhanh cho client **không tự biết kết quả của một request trước đó đã được gửi**. Trạng thái `UNKNOWN` vẫn cần đối soát.

### 20.3. Bulkhead

**Bulkhead** giới hạn tài nguyên mỗi nhóm công việc để sự cố ở một dependency không chiếm toàn bộ worker pool/connection pool.

Ví dụ nếu API chấm bài đang kẹt CSDL, giới hạn số connection hoặc thread dành cho chức năng ấy có thể giúp API tra cứu kết quả **vẫn còn tài nguyên phục vụ**, theo thiết kế kiến trúc.

### 20.4. Load shedding

Khi quá tải, service có thể từ chối công việc mới **sớm và rõ ràng** thay vì nhận vô hạn rồi timeout muộn. Cần trả status/hợp đồng retry phù hợp và không làm rơi công việc đã cam kết theo cách vi phạm nghiệp vụ.

### 20.5. Backoff và circuit breaker bổ trợ nhau

- Backoff giảm tốc độ retry của từng client.
- Retry budget giới hạn tổng lượng retry.
- Circuit breaker giảm lời gọi tới dependency lỗi.
- Bulkhead giới hạn blast radius của sự cố.
- Backpressure giới hạn lượng công việc chưa xử lý.

Không cơ chế nào trong số ấy tự thay **transaction hoặc idempotency**.

## 21. Hedged requests: gửi bản sao trước khi timeout

Trong những hệ thống muốn giảm **tail latency**, client có thể gửi **bản sao yêu cầu** tới endpoint khác nếu yêu cầu đầu vẫn chậm. Kỹ thuật này thường gọi **hedging**.

~~~text
t=0       gửi read request tới Replica A
t=100ms   A chưa trả -> gửi cùng read tới Replica B
t=140ms   B trả -> client dùng response B
t=180ms   A trả muộn -> bỏ response A
~~~

### 21.1. Tại sao hữu ích?

Khi một replica gặp độ trễ đột biến nhưng replica khác rảnh, hedging có thể giảm thời gian chờ của **read-only operation**.

### 21.2. Tại sao nguy hiểm?

Hedging **tăng tải**, có thể gây response khác nhau do **stale replica**, và nếu dùng cho thao tác có side effect không idempotent, có thể khiến side effect chạy **hai lần ngay trong lúc không có timeout**.

### 21.3. Chỉ dùng khi hợp đồng cho phép

Điều cần xác minh:

- Operation có thực sự **safe/idempotent** không?
- Dữ liệu từ nhiều replica có độ nhất quán nào?
- Nếu hai response khác nhau, nên chọn cái nào?
- Bản sao muộn được hủy/tiêu tài nguyên ra sao?
- Có retry/hedging budget và telemetry không?

### 21.4. “Cancel bản sao thua” không rollback

Ngay cả khi client gửi cancellation cho A sau khi nhận B, A có thể đã xử lý hoặc tiếp tục. Đối với writes, cancellation **không phải biện pháp khử trùng**.

## 22. Queue, acknowledgment và redelivery

Hệ thống xử lý công việc bất đồng bộ có thể nhận request qua HTTP, lưu job vào queue rồi để worker xử lý.

~~~text
Client ----> API ----> Queue ----> Worker ----> Database
                         ^          |
                         |          |
                       ACK / redelivery
~~~

### 22.1. Ý nghĩa của acknowledgment queue

Một **ack của consumer gửi tới broker** theo hợp đồng queue cho biết consumer đã chấp nhận/hoàn tất message theo chính sách, không phải một TCP ACK. Với mô hình có redelivery, nếu worker chưa ack rồi crash, broker có thể **phát lại** message.

### 22.2. Crash sau commit, trước ack

~~~text
Worker A nhận job J
    |
    v
Commit kết quả J vào DB
    |
    X crash trước queue ack

Broker phát lại job J
    |
    v
Worker B nhận job J
~~~

Nếu worker B chỉ nhìn “job vừa nhận” và tạo kết quả mới, một nghiệp vụ có thể được thực hiện hai lần.

### 22.3. At-most-once, at-least-once, exactly-once

Ba tên thường gặp:

- **At-most-once delivery:** theo phạm vi giao thức, không cố giao trùng, nhưng có thể mất message.
- **At-least-once delivery:** có cơ chế phát lại để hướng tới ít nhất một lần trong những điều kiện quy định, nhưng có thể **nhận trùng**.
- **Exactly-once:** phải nêu **rõ phạm vi và giả thiết**: đúng một lần trên log nội bộ, trong một transaction, hay đúng một lần side effect nghiệp vụ?

Không có cơ sở để từ câu “broker hỗ trợ exactly-once” mà kết luận “email tới nhà cung cấp ngoài chắc chắn gửi đúng một lần” nếu không có thiết kế giao dịch và idempotency xuyên các ranh giới đó.

### 22.4. Không ack quá sớm

Nếu worker **ack trước khi commit kết quả**, rồi crash, broker có thể nghĩ job đã hoàn tất nhưng kết quả chưa được lưu. Điều này làm tăng nguy cơ **mất công việc**.

### 22.5. Không ack quá muộn mà không có dedupe

Nếu worker commit trước rồi crash trước ack, job có thể bị phát lại. Cần **deduplication theo ID nghiệp vụ** và quy tắc transaction phù hợp.

### 22.6. Retry của queue cũng cần delay

Nếu job luôn thất bại do schema sai nhưng broker phát lại ngay, có thể tạo **poison-message loop**. Cần:

- Phân loại lỗi retryable và permanent.
- Backoff/delay.
- Giới hạn số lần.
- Dead-letter queue/quarantine theo chính sách.
- Khả năng sửa và chạy lại có kiểm soát.

### 22.7. Queue không tự bảo toàn thứ tự toàn cục

Với nhiều partition hoặc nhiều consumer, thứ tự hoàn thành job có thể khác thứ tự gửi. Nếu thứ tự quan trọng, cần **partition key, sequence number, version hoặc cơ chế ordering** được định nghĩa.

## 23. Transactional outbox và inbox: bắc cầu giữa DB và broker

Một vấn đề điển hình là **dual write**:

~~~text
1. Ghi kết quả vào database
2. Phát sự kiện ResultsCommitted tới broker
~~~

Nếu crash giữa bước 1 và 2, database đã có kết quả nhưng sự kiện **chưa phát**. Nếu phát event trước DB commit, consumer có thể thấy sự kiện cho một kết quả **chưa tồn tại hoặc đã rollback**.

### 23.1. Transactional outbox

Một cách thiết kế:

~~~text
Trong cùng DB transaction:
  - lưu kết quả nghiệp vụ
  - lưu một row trong bảng outbox
COMMIT
    |
    v
Outbox publisher đọc row và gửi event tới broker
    |
    v
Đánh dấu event đã phát theo trạng thái publisher
~~~

Nếu publisher crash sau publish trước khi đánh dấu, event có thể được phát lại. Vì thế **outbox giải quyết mất event khi dual write** nhưng vẫn cần **consumer idempotent**.

### 23.2. Mô hình bảng

~~~sql
CREATE TABLE outbox_events (
    event_id VARCHAR(100) PRIMARY KEY,
    event_type VARCHAR(100) NOT NULL,
    aggregate_id VARCHAR(100) NOT NULL,
    payload_text TEXT NOT NULL,
    delivery_state VARCHAR(40) NOT NULL
);
~~~

Schema chỉ minh họa; production cần quy tắc khóa, thứ tự, retries, dead-letter, retention, quyền và schema evolution.

### 23.3. Transactional inbox/deduplication

Consumer có thể ghi dấu `event_id` trong **cùng transaction** với side effect local:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(100) NOT NULL,
    event_id VARCHAR(100) NOT NULL,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Nếu event đã được xử lý, consumer bỏ qua side effect lặp; nếu chưa, ghi dấu và cập nhật nghiệp vụ trong **transaction phù hợp**.

### 23.4. Không ghi dấu trước rồi bỏ qua phần nghiệp vụ

Phản mẫu:

~~~text
INSERT processed_events(event_id)
COMMIT
crash
UPDATE business_state chưa thực hiện
~~~

Lần redelivery sau thấy event đã được đánh dấu và **bỏ qua**, khiến công việc bị mất. Cần đặt ghi dấu và cập nhật nghiệp vụ trong cùng transaction khi cùng nguồn dữ liệu hỗ trợ.

### 23.5. Outbox không tự ngăn event bị gửi hai lần

Publisher có thể crash sau khi broker đã nhận message mà trước khi DB nhận được xác nhận. Khi khởi động lại, publisher phát lại cùng event. Đây là lý do cần **event ID ổn định** và phía nhận xử lý trùng.

## 24. Saga và tác dụng phụ qua nhiều hệ thống

Giả sử một workflow đặt khóa học trả phí cần:

1. Giữ chỗ trong lớp.
2. Thu tiền qua payment provider.
3. Gửi xác nhận.

Những bước này có thể nằm ở **ba hệ thống với transaction riêng**.

### 24.1. Một transaction DB không bao trùm cả thế giới

Nếu server mở DB transaction rồi gọi payment API, database không có quyền tự **rollback chuyển tiền bên thứ ba** khi kết nối mất.

Một lời gọi payment timeout có thể là:

~~~text
Payment provider: đã trừ tiền
Application:       UNKNOWN
~~~

Lặp payment bằng **ID mới** có thể thu tiền lần nữa.

### 24.2. Saga

**Saga** tổ chức một chuỗi local transactions và các bước phục hồi/compensation theo chính sách:

~~~text
Reserve seat
    |
    v
Charge payment
    |
    +-- success --> Confirm enrollment
    |
    +-- definite failure --> Release seat
    |
    +-- outcome unknown --> Reconcile payment
                              |
                              +-- charged --> Confirm
                              +-- not charged --> Retry safely / Cancel
~~~

Đây là sơ đồ **trạng thái nghiệp vụ**, không phải mọi hệ thống nhất thiết phải dùng một framework Saga.

### 24.3. Compensation không phải rollback hoàn hảo

Ví dụ “refund” sau khi đã thu tiền là **một giao dịch mới**, có thể:

- Mất thời gian.
- Thất bại.
- Phát sinh phí.
- Có lịch sử giao dịch riêng.

Nó không tương đương xóa dấu vết quá khứ như transaction rollback cục bộ chưa commit.

### 24.4. Step ID và idempotency ở mỗi dịch vụ

Một saga có thể dùng:

~~~text
workflow_id = WF-17
reserve_id  = WF-17:reserve
charge_id   = WF-17:charge
refund_id   = WF-17:refund
~~~

Mỗi step có **ID ổn định và trạng thái riêng**. Nếu coordinator crash rồi chạy lại, nó biết bước nào đã commit hay còn chưa biết.

### 24.5. Fencing token và lease

Trong hệ thống dùng lease để chỉ một worker được xử lý, worker cũ có thể **bị pause quá hạn**, worker mới nhận lease, rồi worker cũ bất ngờ tiếp tục. Chỉ có “lease hết hạn” chưa chắc chặn tác vụ cũ ghi dữ liệu.

Một **fencing token** tăng đơn điệu có thể được nguồn tài nguyên kiểm tra để từ chối writer có token cũ, theo thiết kế. Không nên coi lease là khóa tuyệt đối nếu tài nguyên đích không kiểm tra quyền phiên bản.

### 24.6. Mục tiêu là hội tụ về trạng thái hợp lệ

Khi có lỗi mạng, một workflow có thể tạm ở:

~~~text
PENDING_PAYMENT_RECONCILIATION
~~~

Đây là trạng thái trung gian hợp lệ nếu hệ thống có **deadline, người chịu trách nhiệm và cách đối soát**. Tệ hơn là báo thành công giả hoặc tự retry gây double charge.

## 25. Nhất quán dữ liệu và kết quả quan sát có thể bị trễ

Ngay cả khi có một API đối soát, việc tra cứu không phải lúc nào cũng thấy ngay **trạng thái mới nhất** nếu hệ thống dùng cache hoặc replication.

### 25.1. Primary và read replica

~~~text
Client POST
    |
    v
Primary DB: COMMIT operation k-317
    |
    | replication có độ trễ
    v
Replica DB: chưa có operation k-317
    |
    v
Client GET /operations/k-317 -> NOT_FOUND tạm thời
~~~

Nếu API GET đọc replica chậm, client có thể thấy **không tìm thấy** dù primary đã commit. Vậy response `404` từ một endpoint tra cứu được thiết kế yếu không tự chứng minh “operation chưa từng tồn tại”.

### 25.2. Read-your-writes

Một chính sách **read-your-writes** cho phép client theo phiên thấy những thay đổi mà chính nó đã ghi, trong phạm vi bảo đảm. Nhưng ở trường hợp timeout, client chưa biết bản ghi đã commit chưa, nên cần một API có khả năng trả lời **theo nguồn đủ thẩm quyền**.

Có thể chọn:

- Đọc từ primary cho trạng thái quan trọng.
- Dùng token/version nhằm đợi replica bắt kịp.
- Công khai trạng thái `PENDING/UNKNOWN` thay vì trả “không có” ngay.
- Trả kèm dấu phiên bản/độ mới nếu có ý nghĩa.

### 25.3. Eventual consistency không có thời điểm xác định tuyệt đối

**Eventual consistency** thường mô tả các bản sao có thể hội tụ khi không còn cập nhật mới và những giả thiết về việc phân phối dữ liệu được thỏa. Nó **không tự cung cấp deadline** “sau 2 giây mọi replica phải thấy” nếu hệ thống không định nghĩa giới hạn như vậy.

### 25.4. Chọn nguồn có thẩm quyền cho quyết định quan trọng

Đối với “đã trừ tiền?”, dữ liệu trên một dashboard cache có thể bị trễ. Nên dùng:

- Ledger/transaction của payment provider.
- API tra cứu giao dịch theo stable ID.
- Bản ghi commit có thẩm quyền.
- Quy trình đối soát đã được xác định.

**Không quyết định thu tiền lần nữa chỉ vì cache còn hiện trạng thái PENDING.**

### 25.5. Không dùng thời gian im lặng làm bằng chứng

Một message trễ hoặc partition kéo dài có thể khiến client **không nhận được cập nhật trạng thái**. Muốn biết operation chắc chắn không thể hoàn tất nữa, phải có **giao thức/state transition có thẩm quyền** chứ không chỉ kết luận “chờ đủ lâu rồi thì coi như chưa xảy ra”.

## 26. Network partition và giới hạn của việc xác định lỗi

**Network partition** là tình trạng một số thành phần không thể trao đổi thông điệp đúng như mong đợi với thành phần khác trong một khoảng thời gian, dù từng thành phần có thể vẫn đang chạy.

~~~text
Region A                     Region B
Client + API                  Database leader
     |                             |
     +------------ X --------------+
             không liên lạc được
~~~

### 26.1. Không có phản hồi là một quan sát thiếu

Một service có thể không nhận trả lời vì:

- Peer đã crash.
- Packet bị mất.
- Đường truyền mất kết nối.
- Peer đang chậm vì GC/paging/khóa.
- Response bị drop hoặc bị filter.

Trong một mô hình mạng có độ trễ không bị chặn chắc chắn, **không có thuật toán chỉ dùng một finite timeout có thể phân biệt tuyệt đối mọi trường hợp “chậm” với “chết”**.

### 26.2. Failure detector là một cơ chế nghi ngờ

Một health check có thể đánh dấu peer **unhealthy** sau một số lần timeout. Điều đó hữu ích để tránh gửi request tới endpoint có vẻ lỗi, nhưng không phải chứng minh peer **không còn thực hiện side effect**.

### 26.3. Hai worker cùng nghĩ mình có quyền làm

Nếu coordinator bị partition và hai vùng đều nhận mình là leader, có thể sinh **split brain**. Một nguồn tài nguyên có yêu cầu loại trừ nghiêm ngặt cần **cơ chế quyết định quyền sở hữu có thẩm quyền** hoặc giao thức đồng thuận/fencing phù hợp.

Không dùng mỗi biến Boolean `is_leader=True` trong RAM của hai máy để đảm bảo chỉ có một writer.

### 26.4. Ưu tiên không vi phạm bất biến

Trong một số thiết kế, khi không thể chắc chắn có quyền ghi, hệ thống sẽ **từ chối hoặc trì hoãn** thao tác thay vì ghi mù quáng. Đây là đánh đổi giữa **khả dụng khi mất kết nối** và **bảo đảm nhất quán**, tùy loại dữ liệu và mô hình hệ thống.

Không có một chính sách duy nhất cho mọi ứng dụng: đọc bài học đã cache có thể chịu stale tốt hơn **chuyển tiền hoặc đặt chỗ cuối**.

### 26.5. “Exactly once” cần chỉ ra phạm vi

Một kết quả nghiệp vụ cuối có thể đạt “đúng một lần” **theo effect** bằng transaction và dedupe, dù request thực tế được truyền nhiều lần. Đừng biến tuyên bố ấy thành:

> “Dù mọi máy mất kết nối vô hạn, mọi người đều sẽ biết ngay kết quả và không bao giờ phải chờ.”

Khả năng **biết ngay một kết quả từ xa** và khả năng **bảo vệ effect** là hai yêu cầu khác nhau.

## 27. Cancellation, disconnect và side effect còn chạy

Người dùng đóng tab, client timeout hoặc reverse proxy hủy request. Những hành động ấy thường tác động tới **phía đang chờ**, không tự tạo rollback ở phía nhận.

### 27.1. Một lịch cancellation

~~~text
t0  Client gửi POST submit
t1  Server nhận, bắt đầu transaction
t2  Client timeout và đóng kết nối
t3  Server commit transaction
t4  Server cố trả response nhưng socket đã đóng
~~~

Kết quả: **client không nhận xác nhận nhưng trạng thái đã commit**.

### 27.2. Cancellation propagation

Một framework RPC có thể truyền tín hiệu hủy xuống service. Nhưng server phải **kiểm tra tín hiệu ở những điểm phù hợp**. Một thao tác đang chạy ở DB/provider bên ngoài có thể:

- Hoàn tất trước khi hủy được xử lý.
- Không hỗ trợ hủy.
- Hủy được phần chờ nhưng side effect đã xảy ra.

### 27.3. Hai loại hủy cần phân biệt

- **Cancel waiting:** client không muốn đợi response nữa.
- **Cancel business operation:** yêu cầu một bước nghiệp vụ riêng để dừng công việc chưa hoàn tất hoặc bù trừ kết quả đã xảy ra.

Không nên coi một lời gọi `task.cancel()` ở client Python tương đương “đã hoàn tiền”.

### 27.4. Hủy nghiệp vụ thường là một command mới

Ví dụ:

~~~text
POST /enrollments/{id}/cancel
~~~

Server cần kiểm tra state:

~~~text
RESERVED -> CANCELLED          (nếu chưa thanh toán)
CONFIRMED -> REFUND_PENDING    (nếu cần hoàn tiền)
REFUND_PENDING -> REFUNDED     (sau xác nhận provider)
~~~

Mỗi transition có thể cần idempotency key riêng và đối soát nếu request hủy cũng timeout.

### 27.5. Không để job mồ côi vô thời hạn

Một worker có thể nhận job rồi crash hoặc bị mất lease. Hệ thống cần:

- Deadline xử lý.
- Lease/heartbeat với thời hạn phù hợp.
- Worker mới được nhận lại có kiểm soát.
- Dedupe khi nhận lại.
- Tham chiếu trạng thái bền vững.

Mục tiêu không phải “không bao giờ retry”, mà là **retry với quyền sở hữu và tính đúng đã được định nghĩa**.

## 28. Quan sát, đo lường và tìm nguyên nhân timeout

Nhiều hệ thống chỉ log:

~~~text
request failed: timeout
~~~

Dòng này thiếu thông tin để xác định **tầng lỗi, operation nào, có commit chưa và có retry bao nhiêu lần**.

### 28.1. Các ID nên phân biệt

| ID | Nghĩa | Vòng đời |
| --- | --- | --- |
| `operation_id` | Logical operation nghiệp vụ | Ổn định xuyên các lần retry |
| `attempt_id` | Một lần thực hiện nghiệp vụ trong miền dữ liệu, nếu có | Tùy mô hình |
| `network_attempt_id` | Một lần truyền HTTP/RPC cụ thể | Mới cho mỗi lần gửi |
| `request_id` | ID phục vụ quan sát một HTTP request | Có thể khác mỗi retry |
| `trace_id` | Liên kết các span trong một trace phân tán | Tùy hệ thống tracing |
| `job_id/event_id` | Công việc/message trong queue | Có thể ổn định qua redelivery |

Không nên đồng nhất mọi ID thành một trường `id` mơ hồ.

### 28.2. Ví dụ log có tương quan

~~~json
{
  "event": "operation_commit_completed",
  "operation_id": "op-A-317",
  "network_attempt_id": "req-984",
  "phase": "database",
  "state": "COMPLETED",
  "retry_number": 1
}
~~~

Đây là dữ liệu minh họa. Không log access token, mật khẩu, đáp án riêng tư hoặc toàn bộ payment details chỉ để theo dõi timeout.

### 28.3. Mốc thời gian cần ghi

Một request có thể có:

~~~text
t0  request accepted by gateway
t1  handler started
t2  DB transaction started
t3  DB transaction committed
t4  response created
t5  response write attempted
t6  client observed response / client timeout
~~~

Các mốc ở **máy khác nhau** không thể so trực tiếp nếu đồng hồ lệch; dùng tracing/span, logical IDs và quan hệ nhân quả phù hợp. Timestamp đơn độc không chứng minh **server chưa commit**.

### 28.4. Những metric hữu ích

- Tỷ lệ timeout theo **giai đoạn** connect/TLS/read/DB.
- Độ trễ p50/p95/p99 theo endpoint và dependency.
- Số **logical operations** và số **network attempts**.
- Retry rate, retry budget, số request phát lại.
- Số operation đang `UNKNOWN` hoặc `PENDING` quá hạn.
- Tỷ lệ duplicate key/idempotency cache hit.
- Queue backlog, redelivery và dead-letter.
- Số transaction conflict/abort.
- Số vụ đối soát và thời gian tới trạng thái final.

### 28.5. Một chỉ số không đủ

CPU server thấp nhưng request timeout có thể do:

- Chờ network.
- Chờ DB lock.
- Queue backlog.
- Dependency chậm.
- Connection pool cạn.

Nhìn **end-to-end latency và trạng thái từng tầng** thay vì chỉ xem CPU.

### 28.6. Tách lỗi nhanh và lỗi chậm

Một `connection refused`, `TLS handshake failure` và `read timeout` xảy ra ở những giai đoạn khác nhau. Nếu mọi exception bị ghi chung thành `NETWORK_ERROR`, retry policy và việc gỡ lỗi đều bị giảm chất lượng.

Nên lưu một **error category không chứa dữ liệu nhạy cảm** và một **operation ID** có thể tra cứu.

## 29. Kiểm thử lỗi mạng bằng lịch có chủ đích

Các lỗi khó nhất thường xảy ra trong khoảng **giữa side effect và acknowledgment**. Thay vì chỉ chạy HTTP request nhiều lần, hãy **chủ động đặt điểm lỗi**.

### 29.1. Bảng fault injection

| Điểm gây lỗi | Điều mong đợi | Bất biến phải giữ |
| --- | --- | --- |
| Trước khi gửi request | Không có side effect do request này | Không tạo dữ liệu mới |
| Request đã gửi nhưng server chưa nhận | Retry dùng cùng logical operation ID | Không có effect trùng |
| Server nhận, trước transaction | Có thể retry/khôi phục | Không đánh dấu COMPLETED giả |
| Trong transaction trước commit | Rollback theo hợp đồng DB | Không có dữ liệu nửa vời trong cùng transaction |
| Sau commit, trước response | Client thấy UNKNOWN | Retry/đối soát trả đúng một kết quả |
| Sau publish event, trước đánh dấu outbox | Event có thể phát trùng | Consumer dedupe |
| Sau DB commit, trước queue ack | Job redeliver | Không chấm/thu tiền hai lần |
| Trong lúc proxy timeout | Backend có thể vẫn chạy | Không kết luận từ `504` rằng chưa commit |
| Worker chết giữa PENDING và COMPLETED | Có cơ chế recover | Không kẹt vĩnh viễn nếu giả thiết phục hồi được thỏa |

### 29.2. Mô phỏng kết quả chưa biết bằng pure Python

Ta xây một server **giữ trạng thái trong RAM** chỉ để minh họa logic. Nó **không thay thế CSDL có unique constraint/transaction**, không an toàn cho đa tiến trình.

~~~python
class ResponseLost(Exception):
    """Client không nhận được phản hồi dù server có thể đã xử lý."""


class InMemorySubmissionServer:
    def __init__(self) -> None:
        self.results: dict[str, str] = {}

    def submit(
        self,
        operation_id: str,
        attempt_id: str,
        *,
        drop_response: bool = False,
    ) -> str:
        if operation_id in self.results:
            stored_attempt = self.results[operation_id]
            if stored_attempt != attempt_id:
                raise ValueError("Cùng key nhưng attempt khác")
            return "COMPLETED"

        # Mô phỏng commit: ghi dấu vào RAM.
        self.results[operation_id] = attempt_id

        if drop_response:
            raise ResponseLost("Phản hồi bị mất sau khi ghi")
        return "COMPLETED"

    def query(self, operation_id: str) -> str:
        return (
            "COMPLETED"
            if operation_id in self.results
            else "NOT_FOUND"
        )


server = InMemorySubmissionServer()

try:
    server.submit("op-1", "attempt-1", drop_response=True)
except ResponseLost:
    pass

# Phía client chưa có response, nhưng phía server đã ghi.
assert server.query("op-1") == "COMPLETED"

# Gửi lại cùng operation không tạo row thứ hai.
assert server.submit("op-1", "attempt-1") == "COMPLETED"
assert len(server.results) == 1
~~~

**Giới hạn ví dụ:** Dictionary không bền vững, không có auth, không dùng lock và không an toàn giữa nhiều process. Mục đích duy nhất là chứng minh **response mất không làm mất tác dụng phụ đã xảy ra**.

### 29.3. Test với hai request đồng thời

Ở production, cần kiểm thử hai worker cùng gửi `POST` với **cùng key**. Phải quan sát:

- Unique constraint được thực thi.
- Một operation không được commit hai lần.
- Request còn lại nhận `PENDING` hoặc kết quả đã có theo hợp đồng.
- Không có race giữa ghi dấu xử lý và side effect.

Một test tuần tự chỉ gửi request lần 2 **sau khi lần 1 đã hoàn thành** không kiểm tra được cửa sổ tranh chấp đồng thời.

### 29.4. Test timeout và deadline

Kiểm tra:

- Không retry vượt `max_attempts`.
- Không retry khi deadline hết.
- Delay có backoff và jitter trong giới hạn.
- Retry chỉ khi lỗi được phân loại.
- Giữ nguyên idempotency key.
- Không đổi payload một cách âm thầm khi retry.

Nếu dùng sleep thật và assert thời gian chính xác từng mili-giây, test có thể **flaky** vì scheduling của OS.

### 29.5. Tách đồng hồ và hàm sleep khi kiểm thử

Một thiết kế dễ test hơn là truyền vào các phụ thuộc:

~~~python
class FakeClock:
    def __init__(self) -> None:
        self.now = 0.0
        self.sleep_calls: list[float] = []

    def monotonic(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        if seconds < 0:
            raise ValueError("Không thể sleep âm")
        self.sleep_calls.append(seconds)
        self.now += seconds


clock = FakeClock()
deadline = clock.monotonic() + 5.0

clock.sleep(0.5)
assert clock.monotonic() == 0.5
assert deadline - clock.monotonic() == 4.5
assert clock.sleep_calls == [0.5]
~~~

Ví dụ không thực hiện retry đầy đủ; nó minh họa **đồng hồ ảo** giúp mô phỏng deadline/backoff mà không phụ thuộc thời gian thực.

### 29.6. Test eventual consistency

Giả sử primary đã commit nhưng replica chưa thấy. Test cần bảo đảm:

- Query không tìm thấy ở replica không được suy ra “chưa thực hiện” một cách sai.
- Client có thể chờ/đối soát theo hợp đồng.
- Response cuối hội tụ đúng khi replication bắt kịp trong điều kiện thử.

### 29.7. Test cancellation

Gây cancellation:

1. Trước khi gửi.
2. Sau khi gửi nhưng trước commit.
3. Sau commit nhưng trước response.

Sau đó kiểm tra **server state**, không chỉ xem client task đã bị hủy.

### 29.8. Kiểm thử không thay cho thiết kế đúng

Stress test qua 100.000 requests không chứng minh không có race. Cần **transaction, unique constraint, idempotency, deadline và trạng thái bền vững được thiết kế trước**, rồi dùng fault injection để xác nhận implementation.

## 30. Case study: nộp bài trực tuyến khi mạng chập chờn

Một hệ thống học tập có:

- Web client của học viên.
- API nhận bài.
- CSDL lưu `attempt` và kết quả.
- Queue/worker chấm bài khi cần.

Yêu cầu nghiệp vụ: **Một lượt nộp được định danh bởi `attempt_id` phải có kết quả cuối nhất quán; client không được tạo lượt nộp thứ hai chỉ vì request trước timeout**.

### 30.1. Xây hợp đồng từ trước khi viết code

Giả sử:

~~~text
POST /api/submissions
  request:
    attempt_id
    answers
    Idempotency-Key

  response:
    201 Created: submission đã commit, result_ref
    202 Accepted: đã tiếp nhận, còn xử lý
    409 Conflict: cùng key với payload khác / xung đột được định nghĩa
    4xx khác: lỗi đầu vào/quyền theo hợp đồng
    5xx: thất bại phía server, outcome có thể cần đối soát
~~~

Đây là **hợp đồng ví dụ**. Mã HTTP cụ thể phải được API công bố và nhất quán trong implementation; không phải mọi API submission dùng đúng các mã ấy.

### 30.2. ID nghiệp vụ và key truyền thông

~~~text
learner_id       = L-42
attempt_id       = A-317
operation_id     = OP-9e71
idempotency_key  = OP-9e71
network_attempts = req-1, req-2, req-3 ...
~~~

- `attempt_id` nhận diện **lượt làm bài** trong mô hình học tập.
- `operation_id` nhận diện **ý định nộp bài này**.
- `network_attempts` nhận diện các lần truyền.

Nếu người học đổi đáp án và bắt đầu một operation mới theo quy tắc cho phép, API phải định nghĩa rõ version/new attempt. Không dùng lại key cũ cho payload khác rồi hy vọng server tự hiểu.

### 30.3. State machine server

~~~text
NOT_RECEIVED
     |
     v
RECEIVED / VALIDATED
     |
     v
STORED / QUEUED
     |
     v
GRADING
     |
     +----> COMPLETED
     |
     +----> FAILED_RETRYABLE -> QUEUED
     |
     +----> FAILED_FINAL
~~~

Nếu API `POST` chỉ cam kết **nhận và lưu** thay vì chấm xong, trạng thái xác nhận phía client tương ứng là **STORED/QUEUED**, không phải **COMPLETED**.

### 30.4. Timeline: response mất sau commit

| Thời gian giả định | Thành phần | Sự kiện |
| --- | --- | --- |
| 0 ms | Client | Tạo `OP-9e71`, gửi POST |
| 80 ms | API | Xác thực, kiểm tra unique key |
| 130 ms | DB | Commit submission `A-317` |
| 160 ms | API | Tạo response `201` |
| 170 ms | Mạng | Response mất |
| 2000 ms | Client | Timeout và đánh dấu `UNKNOWN` |
| 2200 ms | Client | GET trạng thái `OP-9e71` |
| 2300 ms | API | Trả `STORED`/`COMPLETED` theo hợp đồng |
| 2350 ms | Client | Hiển thị “Đã nhận bài” |

Những con số là **thời gian minh họa**, không phải benchmark. Điểm cần thấy: **commit ở 130 ms**, nhưng client chỉ biết chắc **sau truy vấn đối soát**.

### 30.5. Nếu GET trạng thái cũng timeout

Client vẫn `UNKNOWN`. Có thể:

- Thử GET lại có giới hạn/backoff.
- Hiển thị trạng thái “Đang xác minh”.
- Lưu operation ID để đối soát sau khi mở lại trang.
- Tránh cho người dùng gửi operation mới không cần thiết.

Không biến một mạng kém thành thông báo “đã gửi thành công” nếu chưa có bằng chứng.

### 30.6. Nếu record đang PENDING

API có thể trả:

~~~json
{
  "operation_id": "OP-9e71",
  "state": "PENDING",
  "status_url": "/api/operations/OP-9e71",
  "suggested_poll_after_seconds": 2
}
~~~

Client chờ theo chính sách, không tạo submission mới bằng `attempt_id` khác. Phía server có cơ chế **phát hiện PENDING lâu, lease và recovery**.

### 30.7. Nếu client gửi lại trước khi request cũ hoàn tất

~~~text
Request 1 (OP-9e71) ---------> API Worker A (PENDING)
Request 2 (OP-9e71) ---------> API Worker B
~~~

Worker B không được dựa vào **một dictionary trong RAM riêng** để chống trùng. Nó phải tra **nguồn trạng thái dùng chung có unique constraint/concurrency control**, nhận diện operation đã tồn tại và trả đúng trạng thái.

### 30.8. Nếu hai operation ID khác nhau nhưng cùng attempt ID

Ví dụ người dùng double-click tạo hai operation IDs:

~~~text
OP-9e71 -> attempt A-317
OP-8820 -> attempt A-317
~~~

Unique constraint trên `attempt_id` và rule nghiệp vụ vẫn phải bảo vệ “mỗi lượt làm bài chỉ nộp một lần” theo mô hình được chọn. **Idempotency key không thay business invariant**.

### 30.9. Transaction ghi điểm

Nếu chấm ngay tại API:

~~~text
BEGIN TRANSACTION
  validate attempt and state
  enforce uniqueness/version
  write score
  update operation record
COMMIT
~~~

Nếu chấm qua queue, cần tách:

~~~text
API transaction:
  save submission and outbox event
  COMMIT

Publisher:
  deliver event (có thể trùng)

Worker transaction:
  dedupe event / update score / mark result
  COMMIT
  ack message theo hợp đồng
~~~

Cách này giúp phát hiện/khôi phục công việc khi một worker chết giữa các mốc, **không khẳng định mọi thành phần cùng có một transaction toàn cục**.

### 30.10. Client lưu trạng thái bền vững

Nếu trang bị reload sau khi timeout, client vẫn cần biết operation nào đang chờ. Có thể lưu **một tham chiếu operation không nhạy cảm theo chính sách ứng dụng** hoặc đọc lại từ server theo phiên người học.

Không để một token bí mật trong local storage một cách không cân nhắc, và không coi operation ID là đủ để truy cập bài làm của người khác.

### 30.11. UI nên nói gì?

| Điều client có bằng chứng | Cách diễn đạt phù hợp |
| --- | --- |
| Server xác nhận đã lưu | “Đã nhận bài nộp” |
| Server xác nhận đã chấm | “Đã chấm xong” |
| Server xác nhận từ chối | “Không thể nộp: lý do ...” |
| Đã gửi nhưng hết chờ, chưa biết commit | “Chưa xác minh được kết quả; hệ thống đang kiểm tra” |
| Đang chấm bất đồng bộ | “Đã nhận bài, đang chấm” |

Không nên hiển thị **“Nộp thất bại, nhấn lại để tạo lượt mới”** ngay khi chỉ có read timeout.

### 30.12. Sự cố vận hành: payment provider bị chậm

Giả sử một lớp học có thu phí. API gọi payment provider và bị read timeout. Chiến lược an toàn:

1. Giữ **payment operation ID**.
2. Đặt trạng thái **PAYMENT_UNKNOWN**.
3. Tra cứu payment theo merchant reference/idempotency key.
4. Nếu đã thu, ghi nhận và tiếp tục xác nhận đăng ký.
5. Nếu provider xác nhận chưa thu, xử lý lại theo chính sách.
6. Nếu chưa biết, không tự phát hành một khoản thu mới với ID khác.

**Không dùng ví dụ này như hướng dẫn tích hợp thanh toán cụ thể**: cần tuân thủ hợp đồng/chuẩn của provider và yêu cầu pháp lý/phòng gian lận liên quan.

### 30.13. Bất biến cần kiểm tra

Một mô hình:

\[
\forall a:\quad
\#\{\text{final submission for attempt }a\}\le1.
\]

Nếu quy tắc cho phép nộp lại, bất biến cần mô tả **attempt version** rõ ràng, ví dụ mỗi phiên bản có đúng một kết quả cuối.

Và:

\[
\text{operation confirmed completed}
\Rightarrow
\text{business state durable as promised}.
\]

Nếu API chỉ cam kết tiếp nhận job, vế phải phải là **job đã được lưu bền vững**, không phải điểm số đã tính.

### 30.14. Kế hoạch kiểm thử case study

1. Nộp bình thường.
2. Request mất trước server.
3. Response mất sau DB commit.
4. Worker crash trước commit.
5. Worker crash sau commit trước queue ack.
6. Hai POST cùng key tới hai API instances.
7. Cùng key nhưng khác payload.
8. Cùng attempt ID nhưng khác operation keys.
9. CSDL replica trả trạng thái cũ.
10. Client reload sau timeout.
11. Deadline tổng hết giữa retry/backoff.
12. Provider ngoài trả unknown outcome.

Mỗi ca kiểm tra **trạng thái bền vững, số bản ghi, phản hồi API, số lần side effect và khả năng đối soát**.

## 31. Các ngộ nhận và phản mẫu cần tránh

| Nhận định sai | Vì sao sai | Cách thiết kế tốt hơn |
| --- | --- | --- |
| “Timeout là server không chạy.” | Có thể request đã commit rồi mất response. | Đánh dấu UNKNOWN và đối soát. |
| “TCP đã ACK thì database đã commit.” | ACK xác nhận byte theo TCP, không xác nhận business state. | API receipt và DB state. |
| “Connection reset nghĩa là transaction rollback.” | Reset có thể xảy ra sau commit. | Dùng stable ID/tra cứu. |
| “HTTP `504` chứng minh upstream chưa xử lý.” | Proxy chỉ biết upstream không đáp ứng kịp. | Idempotency cho ghi. |
| “Server trả 500 thì chắc chắn chưa làm gì.” | Lỗi có thể phát sinh sau side effect. | Thiết kế mốc commit/reconciliation. |
| “Dùng POST nên retry luôn không an toàn.” | POST có thể được thiết kế idempotent bằng key. | Dựa vào hợp đồng, không chỉ method. |
| “Dùng PUT thì mọi side effect đều an toàn.” | Webhook/email phụ có thể chạy trùng. | Xác định phạm vi idempotency. |
| “GET có thể dùng để tăng bộ đếm quan trọng.” | Sai ngữ nghĩa safe, nguy hiểm với cache/retry. | Dùng method hợp đồng đúng. |
| “Mỗi retry tạo UUID mới để khỏi trùng.” | Server coi là operation mới. | Giữ cùng key cho cùng logical operation. |
| “UUID là mật khẩu nên không cần auth.” | ID không tự bảo đảm quyền. | Auth và phân quyền theo user/tenant. |
| “Cùng key luôn được trả response cũ dù payload đổi.” | Có thể che thao tác khác hoặc trả dữ liệu sai. | Kiểm tra fingerprint, báo conflict. |
| “Một cache trong worker đủ dedupe.” | Worker khác/RAM restart không dùng cache đó. | Nguồn dùng chung, durable khi cần. |
| “Tôi có unique constraint nên side effect trước insert vẫn ổn.” | Side effect có thể chạy trùng trước khi constraint phát hiện. | Claim trước hoặc side effect transaction/idempotent. |
| “Đã ghi PENDING là xử lý chắc chắn hoàn tất.” | Worker có thể crash. | Lease, recovery, deadline. |
| “Key hết hạn thì mọi retry vẫn được khử trùng.” | Dedupe window có giới hạn. | Retention rõ và business ID bền vững. |
| “Retry ngay nhiều lần sẽ nhanh hơn.” | Có thể khuếch đại overload. | Backoff/jitter/retry budget. |
| “Jitter thay cho idempotency.” | Chờ ngẫu nhiên không xóa side effect cũ. | Dùng key, transaction. |
| “Một timeout 2 giây áp dụng cho mọi pha HTTP.” | Tùy semantics thư viện. | Tách connect/read/write/total. |
| “Mỗi retry được thêm một deadline mới.” | Tổng thời gian có thể vượt nhu cầu. | Deadline tổng và remaining budget. |
| “Dùng wall clock để đo deadline luôn ổn.” | Đồng hồ có thể bị điều chỉnh. | Monotonic clock trong một môi trường. |
| “Chuyển time.monotonic giữa hai máy được.” | Gốc đồng hồ không nhất thiết thống nhất. | Deadline propagation có quy tắc clock. |
| “Client cancel thì server tự rollback.” | Side effect có thể vẫn chạy/đã commit. | Cancellation và business compensation riêng. |
| “Queue ack và TCP ACK giống nhau.” | Khác phạm vi và hợp đồng. | Phân biệt tầng. |
| “Ack job trước commit sẽ an toàn.” | Crash làm mất job chưa lưu. | Commit/ack có recovery phù hợp. |
| “Outbox bảo đảm event không bao giờ trùng.” | Publisher có thể phát lại sau crash. | Consumer dedupe. |
| “Exactly once của broker bảo vệ email ngoài.” | Phạm vi thường không bao trùm external API. | Idempotency provider/đối soát. |
| “Không thấy row ở replica tức là chưa commit.” | Replication lag có thể gây stale read. | Authoritative read/consistency. |
| “Hedged requests luôn làm nhanh.” | Tăng tải, stale reads, side effect trùng. | Chỉ dùng khi safe và có budget. |
| “Circuit breaker báo OPEN là remote đã chết.” | Đây là trạng thái điều phối/nghi ngờ. | Không suy outcome từ breaker. |
| “Thử chạy test vài lần là hết race.” | Không bao phủ các interleaving hiếm. | Fault injection, transaction, invariants. |

### 31.1. Năm câu hỏi trước khi bấm “Retry”

1. **Lần trước có thể đã tạo side effect không?**
2. **Cùng logical operation đã có stable ID chưa?**
3. **Endpoint có hợp đồng idempotency/deduplication không?**
4. **Có còn deadline, quota và retry budget không?**
5. **Có cách hỏi nguồn dữ liệu có thẩm quyền thay vì gửi lại không?**

Nếu chưa trả lời được ba câu đầu cho một **phép ghi quan trọng**, không nên tự động tạo một yêu cầu ghi mới.

## 32. Bài tập thực hành có hướng dẫn giải

### Bài 1 — Timeout xác nhận điều gì?

**Đề:** Client gửi POST, chờ 3 giây không thấy response. Có thể khẳng định server chưa nhận request không?

**Gợi ý giải:** Không. Timeout chỉ khẳng định client **không quan sát được response đúng hạn**; request có thể chưa tới, đang xử lý hoặc đã commit rồi response bị mất.

### Bài 2 — Hai lịch cùng một triệu chứng

**Đề:** Nêu hai lịch thực thi khác nhau đều khiến client nhận timeout, trong đó chỉ một lịch có commit.

**Gợi ý giải:** (1) request bị mất trước server, không commit; (2) server nhận, commit, response mất. Client không phân biệt được nếu chỉ có timeout.

### Bài 3 — TCP ACK và nghiệp vụ

**Đề:** Vì sao TCP ACK không phải bằng chứng một lượt nộp đã được lưu?

**Gợi ý giải:** ACK là sự kiện ở **tầng vận chuyển**, không có ý nghĩa về transaction DB hoặc logic chấm bài. Cần confirmation/receipt ứng dụng.

### Bài 4 — Proxy timeout

**Đề:** Gateway trả `504` trong khi backend có timeout dài hơn. Backend còn có thể commit không?

**Gợi ý giải:** Có nếu không có cơ chế hủy/cắt ngang đảm bảo. `504` cho biết gateway không nhận upstream response kịp thời.

### Bài 5 — Mốc commit

**Đề:** Server commit tại t=200 ms, gửi response nhưng response mất; client timeout t=2 s. Trạng thái client và DB là gì?

**Gợi ý giải:** Client `UNKNOWN`; DB **đã commit**. Không mâu thuẫn.

### Bài 6 — Phân biệt timeout

**Đề:** Connect timeout và read timeout sau POST có cùng rủi ro trùng side effect khi retry không?

**Gợi ý giải:** Không nhất thiết. Nếu xác nhận request chưa gửi, ít rủi ro side effect hơn. Read timeout sau POST có thể là **kết quả chưa biết**; phải xét API/transport/library cụ thể.

### Bài 7 — Retry logical operation

**Đề:** Một lần nộp tạo 3 HTTP attempts. Cần dùng bao nhiêu idempotency key?

**Gợi ý giải:** Thường **một key ổn định cho logical operation** xuyên ba attempts, theo phạm vi API. Không tạo key mới mỗi lần thử.

### Bài 8 — Idempotency của phép gán

**Đề:** `completed=True` và `completed_count += 1`, thao tác nào idempotent theo giá trị cột cuối?

**Gợi ý giải:** Đặt Boolean true có thể idempotent; tăng số nguyên không idempotent. Nếu phép gán còn gửi email, cần xét **toàn bộ side effect**.

### Bài 9 — HTTP POST

**Đề:** POST có thể được retry an toàn khi nào?

**Gợi ý giải:** Khi contract của endpoint bảo vệ **cùng logical operation** bằng idempotency/transaction/dedupe, lỗi được phép retry và còn deadline/budget. Không chỉ dựa vào method.

### Bài 10 — HTTP DELETE

**Đề:** DELETE một tài nguyên lần đầu trả 204, lần sau trả 404. Có thể vẫn idempotent không?

**Gợi ý giải:** Có nếu trạng thái cuối là tài nguyên không còn và semantics phù hợp. Idempotent method không bắt buộc response code giống nhau.

### Bài 11 — Payload đổi giữa retry

**Đề:** Client retry cùng key nhưng đổi answers từ A sang B. Server nên làm gì?

**Gợi ý giải:** Kiểm tra fingerprint và báo **conflict** theo hợp đồng, hoặc yêu cầu operation mới đúng quy tắc. Không âm thầm coi payload mới là giống cũ.

### Bài 12 — Scope key

**Đề:** Hai tenant dùng cùng chuỗi key `k-1`. Có nên coi là cùng một đơn hàng?

**Gợi ý giải:** Không. Cần scope key theo tenant/user/endpoint hoặc mô hình định danh phù hợp; đồng thời áp dụng auth/authorization.

### Bài 13 — Race chống trùng

**Đề:** Hai worker cùng đọc `key absent` rồi cùng gọi payment trước khi insert key. Unique constraint tại bước insert đủ ngăn double charge không?

**Gợi ý giải:** Không. Side effect đã có thể chạy hai lần **trước** khi constraint phát hiện. Phải claim operation nguyên tử trước hoặc dựa vào idempotency ở provider và workflow phục hồi.

### Bài 14 — PENDING bị kẹt

**Đề:** Worker ghi `PENDING` rồi crash. Hệ thống cần thêm gì?

**Gợi ý giải:** Lease/heartbeat, timeout, reconciliation và retry/worker recovery có quyền sở hữu rõ, tránh để operation chờ vô hạn.

### Bài 15 — Cache hết hạn

**Đề:** Idempotency key được giữ 24 giờ, client retry sau 48 giờ. Có chắc request không tạo side effect lần hai?

**Gợi ý giải:** Không nếu dedupe chỉ dựa vào key cache 24 giờ. Cần hợp đồng retention và **business ID/constraint bền vững** nếu nghiệp vụ yêu cầu.

### Bài 16 — Đối soát kết quả

**Đề:** Client đã timeout nhưng `GET /operations/op-7` trả `COMPLETED` từ nguồn có thẩm quyền. Nên tạo một POST mới không?

**Gợi ý giải:** Không. Hiển thị kết quả đã hoàn tất, không tạo operation mới. Truy vấn trạng thái giải quyết phần bất định.

### Bài 17 — Replica chậm

**Đề:** Primary commit rồi replica chưa thấy row. Client GET từ replica nhận “not found”. Có kết luận chắc chưa commit không?

**Gợi ý giải:** Không. Có thể do **replication lag**. Cần consistency contract và tra cứu nguồn đủ thẩm quyền.

### Bài 18 — HTTP 429

**Đề:** Server trả `429` kèm `Retry-After`. Client có nên retry ngay liên tục?

**Gợi ý giải:** Không. Cần tôn trọng hướng dẫn chờ theo phạm vi chính sách, giới hạn deadline/quota và chỉ retry operation an toàn.

### Bài 19 — HTTP 400

**Đề:** API trả lỗi do JSON không hợp lệ. Exponential backoff nhiều lần có sửa được JSON không?

**Gợi ý giải:** Không. Đây thường là lỗi không retryable **cho payload không đổi**; cần sửa dữ liệu đầu vào.

### Bài 20 — Backoff

**Đề:** \(d_0=0.1\) giây, \(d_{\max}=0.8\) giây. Delay exponential không jitter của lần retry 1, 2, 3, 4, 5 là bao nhiêu?

**Gợi ý giải:** \(0.1, 0.2, 0.4, 0.8, 0.8\) giây.

### Bài 21 — Jitter

**Đề:** Vì sao 10.000 client cùng retry chính xác sau 1 giây có thể gây vấn đề?

**Gợi ý giải:** Các client đồng bộ thời điểm và tạo **thundering herd**. Jitter giúp phân tán tải retry.

### Bài 22 — Deadline

**Đề:** Deadline tổng còn 0.4 giây, per-attempt cap 2 giây. Attempt mới nên có timeout nhiều nhất bao nhiêu?

**Gợi ý giải:** Không vượt **0.4 giây**, và có thể nhỏ hơn khi cần dự phòng cleanup; nếu backoff đã lớn hơn remaining budget thì không nên retry.

### Bài 23 — Monotonic time

**Đề:** Vì sao `time.monotonic()` hữu ích khi đo timeout trong một process?

**Gợi ý giải:** Nó phù hợp để tính **thời lượng** mà không bị ảnh hưởng bởi việc wall clock bị điều chỉnh theo cách đồng hồ lịch.

### Bài 24 — Ba tầng cùng retry

**Đề:** Ba tầng lồng nhau, mỗi tầng tối đa 3 attempts. Cận minh họa số gọi tầng sâu là bao nhiêu?

**Gợi ý giải:** \(3^3=27\) nếu mỗi tầng nhân số attempt ở tầng dưới. Điều này cảnh báo **khuếch đại retry**.

### Bài 25 — Retry storm

**Đề:** 200 logical ops/s, trung bình mỗi operation thêm 2 retries. Attempt rate trung bình là bao nhiêu?

**Gợi ý giải:** \(200(1+2)=600\) attempts/s theo giả thiết.

### Bài 26 — Circuit breaker

**Đề:** Circuit breaker chuyển OPEN thì có nghĩa provider đã chắc chắn crash và mọi giao dịch cũ rollback không?

**Gợi ý giải:** Không. OPEN là quyết định **không tiếp tục gọi** theo ngưỡng lỗi/chính sách; kết quả những operation cũ vẫn cần đối soát.

### Bài 27 — Hedged request

**Đề:** Có nên gửi hai bản sao một API trừ tiền không có idempotency tới hai server để giảm độ trễ?

**Gợi ý giải:** Không. Có thể double charge. Hedging phù hợp hơn cho read-only operations có consistency và budget rõ.

### Bài 28 — Queue redelivery

**Đề:** Worker commit DB xong rồi crash trước queue ack. Broker phát lại. Cần cơ chế nào?

**Gợi ý giải:** **Dedupe/idempotency theo job/operation ID**, transaction ở nguồn dữ liệu có thẩm quyền và quy tắc ack.

### Bài 29 — Ack quá sớm

**Đề:** Worker ack message trước khi commit DB rồi crash. Rủi ro gì?

**Gợi ý giải:** Broker có thể coi job đã xong dù business effect chưa commit, gây **mất công việc**.

### Bài 30 — Outbox

**Đề:** Vì sao outbox nên được lưu trong cùng DB transaction với trạng thái nghiệp vụ?

**Gợi ý giải:** Để giảm cửa sổ **business commit nhưng không có record sự kiện cần phát**. Publisher có thể phát trùng nên consumer vẫn cần idempotency.

### Bài 31 — Saga

**Đề:** Payment API timeout sau khi gửi lệnh thu tiền. Có nên gọi refund ngay lập tức mà không tra cứu?

**Gợi ý giải:** Không có đủ bằng chứng đã thu tiền; cần **reconcile payment state** trước, rồi dùng compensation phù hợp với kết quả có thẩm quyền.

### Bài 32 — Cancellation

**Đề:** Người dùng đóng tab sau khi POST. Có thể khẳng định server đã rollback không?

**Gợi ý giải:** Không. Đóng tab/cancel waiting không đồng nghĩa hủy transaction ở remote.

### Bài 33 — Network partition

**Đề:** Peer không trả lời sau 5 giây. Đó là bằng chứng peer đã chết, không thể đang xử lý?

**Gợi ý giải:** Không. Trong mô hình mạng không có giới hạn chắc chắn, peer có thể chậm hoặc bị partition. Timeout là **failure suspicion**, không phải bằng chứng tuyệt đối.

### Bài 34 — Fault injection

**Đề:** Chọn đúng điểm cắt mạng để kiểm tra tình huống “DB đã commit nhưng client vẫn timeout”.

**Gợi ý giải:** Cố ý **drop response sau khi transaction commit và trước khi client nhận**, rồi kiểm tra rằng client có thể query/retry cùng ID mà không tạo dữ liệu trùng.

### Bài 35 — Hai worker cùng key

**Đề:** Hai server processes cùng nhận POST với key `op-5`. Vì sao mutex Python trong một process không đủ?

**Gợi ý giải:** Mỗi process có lock riêng; cần nguồn chung với **unique constraint/transaction và conflict handling**.

### Bài 36 — UI khi outcome unknown

**Đề:** Sau read timeout của request nộp bài, thông báo nào phù hợp hơn: “Bạn chưa nộp” hay “Chưa xác minh được trạng thái, đang kiểm tra”?

**Gợi ý giải:** Thông báo thứ hai, vì không nhận response chưa chứng minh chưa commit.

### Bài 37 — Side effect phụ

**Đề:** API `PUT /profile` thay dữ liệu giống hệt mỗi lần nhưng lại gửi một email cho mỗi retry. Toàn bộ nghiệp vụ đã idempotent chưa?

**Gợi ý giải:** Chưa nếu email trùng là một side effect không được phép. Phải xác định phạm vi idempotency bao gồm email/event.

### Bài 38 — Điểm xác nhận

**Đề:** API chấm bài bất đồng bộ trả `202 Accepted`. Client có thể hiển thị “Đã chấm xong” không?

**Gợi ý giải:** Không trừ khi hợp đồng có bằng chứng khác. `202` có thể chỉ xác nhận **đã tiếp nhận để xử lý**; cần endpoint trạng thái và kết quả cuối.

### Bài 39 — Idempotency key và version

**Đề:** Người học thay đổi đáp án sau lần nộp đã commit. Có nên retry cùng key với payload mới?

**Gợi ý giải:** Không. Cần tuân quy tắc sửa/nộp lại, thường tạo **operation/version mới** nếu được cho phép; key cũ đại diện payload cũ.

### Bài 40 — Phân biệt ba lớp xác nhận

**Đề:** Với một job nộp bài, phân biệt TCP ACK, HTTP response `202` và DB commit.

**Gợi ý giải:** TCP ACK liên quan byte stream; HTTP `202` là **thông báo ứng dụng đã chấp nhận xử lý** theo hợp đồng; DB commit là mốc lưu thay đổi có hiệu lực theo bảo đảm DBMS. Không thay thế lẫn nhau.

## 33. Checklist trước khi triển khai retry một thao tác quan trọng

~~~text
[ ] Tôi phân biệt timeout với lỗi nghiệp vụ đã được xác nhận.
[ ] Tôi biết request và response có thể bị mất riêng biệt.
[ ] Tôi có một trạng thái UNKNOWN cho outcome chưa xác minh.
[ ] Tôi không coi TCP ACK là xác nhận DB commit.
[ ] Tôi không suy ra HTTP 500/504 luôn đồng nghĩa chưa xử lý.
[ ] Tôi phân biệt timeout connect, write, read và deadline tổng.
[ ] Tôi biết semantics timeout của HTTP client đang sử dụng.
[ ] Tôi có một logical operation ID ổn định xuyên retry.
[ ] Tôi không tạo idempotency key mới cho mỗi lần thử.
[ ] Tôi giới hạn key theo user/tenant và operation type.
[ ] Tôi xác thực/phân quyền mỗi request, kể cả retry/tra cứu.
[ ] Tôi kiểm tra fingerprint khi cùng key có payload khác.
[ ] Tôi biết khi nào key hết hạn và dedupe còn tác dụng không.
[ ] Tôi có một business ID hoặc constraint đủ bền vững khi cần.
[ ] Tôi chống race hai worker cùng tạo operation.
[ ] Tôi không làm side effect trước khi claim không an toàn.
[ ] Tôi xác định đúng ranh giới transaction và trạng thái kết quả.
[ ] Tôi có phục hồi cho PENDING bị kẹt.
[ ] Tôi có endpoint/nguồn đối soát khi client ở UNKNOWN.
[ ] Tôi không coi read replica chưa có row là kết luận cuối.
[ ] Tôi phân loại lỗi retryable và permanent.
[ ] Tôi không retry vô hạn lỗi quyền hoặc payload sai.
[ ] Tôi có max attempts và tổng deadline.
[ ] Tôi dùng monotonic clock cho khoảng thời gian cục bộ.
[ ] Tôi truyền ngân sách còn lại cho các call downstream phù hợp.
[ ] Tôi có exponential backoff và jitter.
[ ] Tôi tôn trọng Retry-After theo chính sách và deadline.
[ ] Tôi có retry budget hoặc giới hạn tải khi cần.
[ ] Tôi biết proxy/SDK/service mesh có tự retry hay không.
[ ] Tôi tránh retry bị nhân qua nhiều tầng.
[ ] Tôi hiểu circuit breaker không xác nhận outcome cũ.
[ ] Tôi không hedging writes khi chưa có bảo đảm an toàn.
[ ] Tôi có cơ chế backpressure cho hàng đợi.
[ ] Tôi biết worker commit rồi crash trước ack sẽ gây redelivery.
[ ] Tôi dùng outbox/inbox hoặc giao thức phục hồi phù hợp.
[ ] Tôi không coi exactly-once trong broker là end-to-end.
[ ] Tôi định nghĩa trạng thái và compensation khi gọi dịch vụ ngoài.
[ ] Tôi phân biệt cancel waiting với cancel business operation.
[ ] Tôi quan sát logical operations và network attempts riêng.
[ ] Tôi có log/trace ID mà không lộ dữ liệu nhạy cảm.
[ ] Tôi chủ động test drop response SAU commit.
[ ] Tôi test hai request đồng thời cùng idempotency key.
[ ] Tôi test worker crash sau commit trước queue ack.
[ ] Tôi test retry sau timeout, reload, replica lag và deadline hết.
[ ] Tôi xem xét cả safety lẫn liveness trong các ca lỗi mạng.
~~~

## 34. Tổng kết: biết mình chưa biết kết quả cũng là một phần của tính đúng

Một **timeout** chỉ báo rằng bên chờ **chưa quan sát được điều kiện hoàn thành đúng hạn**. Nó không chứng minh request chưa tới server, không chứng minh transaction đã rollback, và không bảo đảm side effect sẽ không tiếp tục xuất hiện. Khi **request hoặc response có thể mất**, việc một client chưa biết kết quả là một trạng thái bình thường của hệ phân tán, cần được mô hình hóa rõ thay vì ép thành hai nhãn “thành công/thất bại”.

**Retry** giúp hệ thống phục hồi khỏi lỗi tạm thời, nhưng nó cũng có thể tạo **đồng thời, tác dụng phụ trùng và retry storm**. Vì vậy phải kết hợp **logical operation ID, idempotency, transaction/unique constraint, API đối soát, deadline tổng, backoff có jitter và giới hạn tải**. Với queue và nhiều dịch vụ, cần nghĩ đến **redelivery, outbox/inbox, saga và kết quả chưa biết của dependency ngoài**. Một “exactly-once” hữu ích phải luôn nêu rõ **tác dụng nào được bảo đảm đúng một lần và trong phạm vi nào**.

Tư duy cốt lõi là phân biệt **sự thật phía hệ thống** với **bằng chứng mà một bên quan sát đã nhận được**. Khi không có đủ bằng chứng, hãy giữ trạng thái `UNKNOWN`, truy vấn nguồn có thẩm quyền và xử lý retry theo hợp đồng đã được thiết kế. Mục tiêu không phải làm mạng không bao giờ lỗi, mà là **giữ bất biến nghiệp vụ và tạo được con đường phục hồi đúng ngay cả khi mạng lỗi, phản hồi mất hoặc worker khởi động lại**.
