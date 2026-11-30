# Hết thời gian chờ, thử lại và thao tác lũy đẳng

Trong một ứng dụng chỉ chạy trên một tiến trình, lời gọi hàm thường kết thúc bằng **kết quả** hoặc **ngoại lệ** trong cùng một môi trường thực thi. Khi công việc phải đi qua mạng, có nhiều điểm có thể thất bại: kết nối không thiết lập được, request gửi được một phần, server nhận nhưng xử lý chậm, transaction đã commit nhưng response thất lạc, hoặc kết nối bị đóng đúng lúc client đợi kết quả.

Vì vậy, câu trả lời **“request đã timeout”** không đồng nghĩa **“server chưa thực hiện”**. Nếu client tự gửi lại một yêu cầu tạo đơn hàng, trừ tiền hoặc ghi danh mà không có cơ chế bảo vệ, người dùng có thể nhận hai đơn hàng, bị ghi danh hai lần hoặc chịu hai khoản phí. Ngược lại, nếu không thử lại bất cứ lỗi tạm thời nào, hệ thống có thể bỏ lỡ những thao tác lẽ ra sẽ thành công khi mạng hồi phục.

Ba công cụ nền tảng để giải quyết tình huống ấy là **hết thời gian chờ (timeout/deadline)**, **thử lại (retry)** và **thao tác lũy đẳng (idempotent operation)**. Chúng không hoạt động độc lập: timeout quyết định khi nào client dừng đợi, retry quyết định có gửi lại không, còn lũy đẳng quyết định liệu thực hiện lại có tạo thêm tác dụng phụ hay không. Hệ thống thực tế còn cần **giao dịch, khóa/constraint, quản lý trạng thái, idempotency key, giới hạn tải và khả năng quan sát** để bảo đảm tính đúng.

Bài thuộc chương **Hệ thống phân tán** của **COMPUTER_SCIENCE_FUNDAMENTALS**, với phạm vi xây dựng nền tảng khoa học máy tính qua tư duy tính toán, biểu diễn thông tin, logic, thuật toán, cấu trúc dữ liệu và độ phức tạp; kết nối các khái niệm với hệ điều hành, mạng, cơ sở dữ liệu và các bài toán thực tế. Các ví dụ minh họa API, Python, SQL và message broker ở mức thiết kế, không giả định một giao thức hay nhà cung cấp dịch vụ cụ thể tự cung cấp mọi bảo đảm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích tại sao trong hệ phân tán **không thể suy trạng thái xử lý ở server chỉ từ timeout phía client**.
2. Phân biệt **connection timeout, read/response timeout, per-attempt timeout, end-to-end deadline**.
3. Xác định khi nào nên retry lỗi mạng, HTTP 429/503 và khi nào không nên retry lỗi nghiệp vụ.
4. Mô tả **exponential backoff, jitter, retry budget, Retry-After** và giới hạn số lần thử.
5. Phân biệt ngữ nghĩa **at-most-once, at-least-once** và mục tiêu **effectively-once** đối với một tác dụng phụ nghiệp vụ.
6. Giải thích ý nghĩa toán học của thao tác lũy đẳng và phạm vi áp dụng khi thiết kế API.
7. Phân biệt **safe method**, **idempotent method** và **thao tác có kết quả phản hồi giống nhau**.
8. Thiết kế idempotency key có **phạm vi, thời hạn, fingerprint payload và lưu kết quả** rõ ràng.
9. Phân tích lỗi trong mô hình **check-then-insert**, và biết cách dùng **unique constraint + transaction**.
10. Giải thích cơ chế lưu **ý định xử lý, trạng thái đang chạy, kết quả cuối và response replay**.
11. Xác định những side effects cần được xử lý qua **transactional outbox/inbox** hoặc cơ chế tương đương.
12. Phân biệt **delivery guarantee của message broker** với **đúng một lần của hiệu ứng nghiệp vụ**.
13. Giải thích vai trò **ordering, version, compare-and-swap, optimistic concurrency và fencing token**.
14. Hiểu các nguy cơ **retry storm, thundering herd, cascading failure, queue growth**.
15. Thiết kế thử nghiệm **fault injection** cho tình huống request được thực thi nhưng response bị mất.
16. Đưa ra chính sách **deadline xuyên suốt chuỗi service** thay vì mỗi tầng retry độc lập vô hạn.
17. Đo retry rate, timeout rate, dedup hits, duplicate conflicts và trạng thái xử lý ở hệ thống sản xuất.
18. Phân tích những tình huống thực tế như ghi danh khóa học, thanh toán, gửi thông báo và xử lý bài nộp.
19. Chọn mức nhất quán/độ bền phù hợp thay vì tuyên bố mọi hệ thống có thể bảo đảm “exactly once” tuyệt đối.
20. Tự kiểm tra thiết kế để hạn chế **mất dữ liệu, nhân đôi hiệu ứng và quá tải** khi một thành phần gặp lỗi.

## 2. Một yêu cầu đi qua những ranh giới nào?

Một lời gọi HTTP từ client tới database có thể đi qua:

~~~mermaid
flowchart LR
    C["Client"] --> P["Load balancer / proxy"]
    P --> S["Service"]
    S --> DB["Database"]
    S --> Q["Message queue"]
    Q --> W["Worker"]
~~~

Mỗi mũi tên là một **ranh giới giao tiếp hoặc tài nguyên** có thể trễ hoặc lỗi. Ngay trong một máy, thread scheduling, pool kết nối và I/O có thể tạo thời gian chờ. Qua mạng, client và server **không chia sẻ một đồng hồ hoặc trạng thái bộ nhớ mặc nhiên nhất quán**.

### 2.1. Các điểm thất bại

- Client không kết nối được tới proxy.
- Proxy nhận request nhưng không gửi được tới server.
- Server nhận request, đang chờ DB.
- DB commit thành công nhưng server bị dừng trước khi trả response.
- Server trả response nhưng kết nối mạng bị ngắt.
- Client nhận response nhưng ứng dụng bị crash trước khi lưu trạng thái.
- Worker xử lý message rồi crash trước khi gửi acknowledgment.

Những trường hợp này có thể dẫn đến **cùng một biểu hiện phía client: không nhận được câu trả lời đúng hạn**, nhưng trạng thái nghiệp vụ ở server rất khác nhau.

### 2.2. Partial failure là gì?

**Lỗi từng phần (partial failure)** nghĩa là một số thành phần hoạt động, một số thành phần không hoặc chậm. Hệ thống phân tán không nhất thiết cùng chết hoặc cùng khỏe ở mọi nơi.

### 2.3. Không nên xem network call như function call thuần

Một lời gọi hàm cục bộ và một lời gọi qua mạng có khác biệt về **độ trễ, khả năng quan sát trạng thái, retry, serialization, cancellation, timeout và tác dụng phụ**. Chỉ dùng cú pháp API giống hàm không xóa các khác biệt này.

## 3. Kịch bản cơ bản: server đã xử lý nhưng client timeout

Giả sử người học nhấn nút **Ghi danh**:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Enrollment Service
    participant D as Database
    C->>S: POST /enrollments
    S->>D: INSERT enrollment + COMMIT
    D-->>S: COMMIT thành công
    Note over C,S: Response bị mất hoặc đến quá deadline
    C--xS: Không nhận response
    Note over C: Client báo timeout, trạng thái chưa rõ
~~~

Client không có bằng chứng request chưa được xử lý. Nếu tự gửi lại cùng hành động bằng một request mới độc lập, database có thể nhận **thêm một thao tác**.

### 3.1. Bốn kết cục cần phân biệt

| Điều xảy ra | Client thấy gì? | Server thực tế |
| --- | --- | --- |
| Request chưa tới server | Timeout/lỗi kết nối | Chưa có side effect |
| Server đang xử lý | Timeout | Có thể vẫn xử lý tiếp |
| Server đã commit, response mất | Timeout | Side effect đã xảy ra |
| Response tới client đúng hạn | Thành công | Kết quả đã được công bố |

### 3.2. Timeout là sự kiện về quan sát

Timeout nói rằng **trong ngân sách chờ**, bên chờ chưa nhận được kết quả cần thiết. Nó **không phải bản án** về kết quả giao dịch.

### 3.3. Kiểm tra trạng thái ở nơi có thẩm quyền

Khi kết quả không rõ, có thể kiểm tra một tài nguyên theo định danh ổn định, ví dụ **GET /enrollments/by-request/{id}**, hoặc retry với cùng idempotency key.

### 3.4. Không hỏi người dùng “bấm thêm lần nữa” một cách mù quáng

Giao diện nên ghi nhận trạng thái **đang xác minh** hoặc **chưa rõ**, thay vì khuyến khích gửi một giao dịch thứ hai không liên quan.

## 4. Timeout là gì và khác lỗi cuối cùng ra sao?

**Timeout** là cơ chế giới hạn **thời gian chờ** của một hoạt động. Khi giới hạn bị vượt, chương trình nhận thông báo hoặc ngoại lệ timeout theo API đang dùng.

### 4.1. Timeout không luôn có nghĩa thao tác đã bị hủy

Một HTTP client ngừng đợi không tự dừng transaction ở database. Một worker từ xa cũng có thể tiếp tục xử lý sau khi client đã đóng kết nối.

### 4.2. Timeout không chỉ là lỗi mạng

Nó có thể xuất hiện vì:

- Hàng đợi kết nối trong client.
- DNS chậm.
- TLS handshake chậm.
- Đợi chỗ trong connection pool.
- Server bị CPU contention.
- Lock contention trong database.
- Query chậm hoặc I/O storage.
- Packet loss và congestion trên mạng.
- Proxy quá tải.
- Response lớn truyền chậm.

### 4.3. Timeout khác deadline

- **Timeout:** khoảng chờ tối đa cho một thao tác, ví dụ 500 ms.
- **Deadline:** thời điểm đến hạn của toàn bộ việc cần hoàn thành, ví dụ mốc thời gian đo được bằng đồng hồ monotonic ở tiến trình đang quản lý.

Một request tổng có thể có deadline 2 giây, còn từng lần gọi database có timeout nhỏ hơn.

### 4.4. Không đo deadline dài bằng wall clock tùy tiện

Wall clock có thể bị điều chỉnh bởi đồng bộ giờ/NTP hoặc thiết lập hệ thống. Trong cùng tiến trình, nên ưu tiên **monotonic clock** để tính thời gian đã trôi qua.

## 5. Các kiểu timeout trong một HTTP request

| Loại | Hoạt động được giới hạn | Điểm cần chú ý |
| --- | --- | --- |
| **DNS resolution timeout** | Phân giải tên | Không phải mọi thư viện cung cấp riêng |
| **Connect timeout** | Thiết lập kết nối transport | Có thể chưa bao gồm TLS hoặc có cách tính riêng |
| **TLS handshake timeout** | Bắt tay bảo mật | Phụ thuộc client/stack |
| **Pool acquisition timeout** | Đợi một connection từ pool | Không nhất thiết trùng network timeout |
| **Write timeout** | Gửi dữ liệu request | Có thể mới gửi được một phần |
| **Read timeout** | Chờ bytes từ phản hồi | Một số client tính theo thời gian không có byte, không phải tổng response |
| **Per-attempt timeout** | Một lần gọi gồm nhiều giai đoạn | Cần xem API hỗ trợ gì |
| **Total/end-to-end deadline** | Toàn bộ quy trình, gồm retry | Tránh từng tầng tự kéo dài vô hạn |

### 5.1. Đừng suy mọi thư viện hiểu một tham số timeout giống nhau

Một client đặt **timeout=1** có thể hiểu là per-operation socket timeout, không phải bảo đảm **toàn bộ request hoàn tất trong đúng 1 giây**. Phải đọc hợp đồng cụ thể.

### 5.2. Connect timeout quá dài gây nghẽn pool

Nếu hàng nghìn request cùng chờ những kết nối không thành công, chúng có thể chiếm task, thread và giới hạn connection, làm downstream còn khỏe cũng bị ảnh hưởng.

### 5.3. Read timeout quá ngắn gây false timeout

Một service bình thường có p99 800 ms có thể tạo nhiều timeout giả nếu mọi request đều bị cắt ở 200 ms. Client retry tăng tải và có thể làm hệ thống tệ hơn.

### 5.4. Timeout quá dài cũng có hại

Một request bị giữ nhiều phút có thể tăng số việc in-flight, RAM, số kết nối và độ trễ người dùng. Timeout cần phản ánh **SLO, phân phối latency và nguồn lực**.

## 6. Deadline xuyên qua nhiều dịch vụ

Giả sử một yêu cầu cần:

~~~text
API Gateway -> Authentication -> Course Service -> Payment Service -> DB
~~~

Nếu mỗi hop có timeout 2 giây và các lần gọi nối tiếp, tổng thời gian có thể vượt xa ngân sách 2 giây người dùng mong muốn.

### 6.1. Ngân sách còn lại

Tại thời điểm t, nếu deadline là D:

\[
B(t)=\max(0,D-t).
\]

Mỗi lời gọi con chỉ nên được phép sử dụng **một phần phù hợp của B(t)**, sau khi trừ overhead dự phòng.

### 6.2. Ví dụ

~~~text
Ngân sách API tổng:      2000 ms
Xác thực xong:             150 ms
Lấy cấu hình:              100 ms
Ngân sách còn lại:        1750 ms
Dự phòng serialize/response: 150 ms
Ngân sách downstream tối đa có thể cấp: 1600 ms
~~~

### 6.3. Gửi deadline qua mạng

Một hệ thống có thể truyền **timeout còn lại** hoặc một trường deadline đã được quy ước giữa services. Nếu dùng thời điểm tuyệt đối qua các máy, cần xử lý **clock skew** và cách so sánh; không nên cho rằng mọi đồng hồ máy hoàn toàn đồng bộ.

### 6.4. Khi deadline hết

Caller có thể ngừng chờ, hủy task cục bộ và trả lỗi phù hợp. **Không được mặc định mọi công việc con ở xa bị hoàn tác**. Với side effects quan trọng, cần trạng thái truy vấn lại/idempotency.

## 7. Retry là gì?

**Retry** là thực hiện lại một hoạt động sau khi lần thử trước thất bại hoặc kết quả không được xác nhận.

Ví dụ:

~~~text
Attempt 1 -> lỗi kết nối tạm thời
Đợi 100 ms
Attempt 2 -> nhận HTTP 503
Đợi 300 ms
Attempt 3 -> HTTP 200
~~~

### 7.1. Tại sao retry hữu ích?

Nhiều lỗi có tính tạm thời:

- Mất một gói/kết nối.
- Một instance vừa restart.
- Một backend tạm bận.
- DNS/network endpoint chuyển đổi trong thời gian ngắn.
- Một lock conflict có thể xử lý sau khi giao dịch khác hoàn tất.

### 7.2. Retry không chữa lỗi vĩnh viễn

Những lỗi như input không hợp lệ, thiếu quyền hoặc tài nguyên không tồn tại theo nghiệp vụ thường không tự biến mất nếu gửi lại cùng dữ liệu.

### 7.3. Retry có thêm chi phí

Mỗi lần thử có thể dùng:

- Băng thông, kết nối.
- CPU server.
- Transaction, lock và I/O.
- Bộ nhớ queue và cache.
- Quota của dịch vụ bên ngoài.

Retry **có khả năng khuếch đại tải đúng lúc hệ thống đang gặp lỗi**.

### 7.4. Retry phải có điều kiện an toàn

Trước khi gửi lại, cần trả lời:

1. Đây có thể là lỗi tạm thời không?
2. Có còn ngân sách thời gian không?
3. Thao tác có thể được lặp an toàn không?
4. Hệ thống có đang bị quá tải do retry không?
5. Có thông báo Retry-After hoặc chỉ thị tương đương không?

## 8. Phân loại lỗi để quyết định retry

| Tình huống | Có thể retry? | Điều kiện |
| --- | --- | --- |
| Không thiết lập kết nối tới host | Thường có thể | Không vượt budget; xem lỗi/config |
| Connection reset giữa request | Có thể | Hiệu ứng server có thể không rõ, phải idempotent |
| Read timeout sau khi gửi POST | Cẩn trọng | Có idempotency key/truy vấn trạng thái |
| HTTP 429 Too Many Requests | Có thể | Tôn trọng Retry-After/quota và backoff |
| HTTP 503 Service Unavailable | Có thể | Lỗi tạm thời; giới hạn nỗ lực |
| HTTP 502/504 từ gateway | Có thể | Xem idempotency và chính sách retry |
| HTTP 400 validation sai | Thường không | Sửa dữ liệu đầu vào |
| HTTP 401/403 | Thường không retry giống hệt | Cần credentials/quyền phù hợp |
| HTTP 404 | Thường không | Trừ khi hợp đồng mô tả eventual creation |
| HTTP 409 Conflict | Tùy nghiệp vụ | Có thể phải đọc trạng thái mới, không retry mù |
| HTTP 412 Precondition Failed | Không retry nguyên trạng | Làm mới ETag/version và hòa giải |
| Một giao dịch bị serialization failure | Có thể | Retry toàn bộ transaction khi DBMS/logic cho phép |
| Parser/cấu hình sai | Không nên | Thay code hoặc cấu hình |

### 8.1. Mã HTTP không phải toàn bộ sự thật

Một response 500 có thể xuất hiện **sau khi** phần lớn side effects đã xảy ra. Retry POST không idempotent chỉ dựa vào status 500 vẫn nguy hiểm.

### 8.2. 409 có thể cần giải quyết xung đột

Nếu người học đã ghi danh, client nên hiển thị **đã tồn tại** hoặc đọc trạng thái hiện có thay vì liên tục gửi yêu cầu mới.

### 8.3. Phân biệt transport retry và application retry

Proxy hoặc HTTP client library có thể retry ở tầng thấp. Ứng dụng cũng có thể retry. Nếu không biết các tầng đang làm gì, tổng số lần thực thi có thể vượt xa kế hoạch.

## 9. Exponential backoff

Khi request thất bại liên tiếp, việc thử lại sau các khoảng chờ tăng dần giúp giảm tần suất tác động lên hệ thống.

Một mô hình:

\[
d_k=\min(d_{\max},d_0\,2^k),
\]

với \(k=0,1,2,\ldots\) là số lần đã thất bại trước khoảng chờ đó.

Ví dụ:

~~~text
d0 = 100 ms, dmax = 1600 ms
Chờ sau lỗi lần 1:  100 ms
Chờ sau lỗi lần 2:  200 ms
Chờ sau lỗi lần 3:  400 ms
Chờ sau lỗi lần 4:  800 ms
Chờ sau lỗi lần 5: 1600 ms
Chờ sau lỗi tiếp:  1600 ms (giới hạn)
~~~

### 9.1. Vì sao không retry ngay?

Nếu service đang quá tải, retry ngay tạo thêm request trong khi nó chưa kịp phục hồi. Những lần retry sát nhau có thể chiếm CPU/queue mà không tăng tỷ lệ thành công.

### 9.2. Vì sao cần giới hạn?

Exponential backoff không có trần có thể chờ quá lâu so với nhu cầu người dùng; vẫn cần **dmax**, số lần thử và deadline tổng.

### 9.3. Backoff không tự giải quyết thundering herd

Một nghìn client gặp lỗi cùng lúc, cùng chờ chính xác 100, 200, 400 ms có thể **đồng bộ tạo những đợt tải**. Cần **jitter**.

## 10. Jitter: phân tán thời điểm retry

**Jitter** là thành phần ngẫu nhiên có kiểm soát trong khoảng chờ retry.

### 10.1. Full jitter

Một công thức thường dùng:

\[
d_k^{\text{jitter}} \sim U(0,\min(d_{\max},d_0 2^k)).
\]

Tức là chọn ngẫu nhiên thời gian chờ giữa 0 và trần exponential hiện tại.

### 10.2. Equal jitter

Một biến thể chọn khoảng từ nửa trần tới trần:

\[
d_k^{\text{equal}}\sim U(c_k/2,c_k),
\quad c_k=\min(d_{\max},d_0 2^k).
\]

### 10.3. Decorrelated jitter

Có thể chọn khoảng chờ dựa trên khoảng trước, chẳng hạn dùng giá trị ngẫu nhiên giữa mức nền và nhiều lần khoảng chờ trước, có trần. Công thức cụ thể cần nhất quán với triển khai.

### 10.4. Không có biến thể tối ưu tuyệt đối

Lựa chọn phụ thuộc latency SLO, độ lớn cụm client, đặc điểm lỗi và mức độ quá tải. **Full jitter** là một điểm xuất phát hữu ích, không phải bảo đảm mọi workload đạt kết quả tốt nhất.

### 10.5. Jitter không miễn phí về thời gian

Chờ lâu hơn làm tăng latency của yêu cầu thành công cuối cùng; điều này phải phù hợp deadline và trải nghiệm người dùng.

## 11. Retry budget và giới hạn nỗ lực

Một chính sách retry tốt thường giới hạn đồng thời:

- **Max attempts:** tổng số lần gọi, gồm lần đầu.
- **Overall deadline:** tổng thời gian cho toàn bộ quá trình.
- **Delay cap:** khoảng chờ lớn nhất.
- **Retry budget ở cấp service:** số yêu cầu retry được phép so với lưu lượng thành công/gốc.
- **Concurrency limit:** số retry đang chạy đồng thời.

### 11.1. Tại sao không chỉ có max attempts?

Nếu mỗi lần gọi có timeout 30 giây và thử 5 lần, tổng thời gian có thể vượt 2 phút dù người dùng chỉ chấp nhận 3 giây.

### 11.2. Ví dụ ngân sách 1,5 giây

~~~text
Deadline tổng: 1500 ms
Attempt 1: tối đa 400 ms
Backoff:   120 ms
Attempt 2: tối đa 400 ms
Backoff:   230 ms
Attempt 3: chỉ còn tối đa 350 ms
Dự phòng trả kết quả: tùy cấu hình
~~~

Ở ví dụ lý tưởng, tổng đã dùng 400+120+400+230=1150 ms, còn 350 ms trước deadline, chưa kể overhead. Đó là lý do **attempt timeout phải được cắt theo thời gian còn lại**.

### 11.3. Retry budget ở cấp hệ thống

Giả sử request gốc là 1000/s, đặt ngân sách tối đa 10% số yêu cầu gốc dành cho retry theo cửa sổ phù hợp. Khi retry bắt đầu quá nhiều, có thể bỏ một số retry thay vì liên tục gây thêm tải.

Đây là **ví dụ chính sách**, không phải một con số chuẩn bắt buộc.

### 11.4. Khi ngân sách hết

Có thể trả lỗi rõ ràng, cho người dùng truy vấn trạng thái hoặc đưa việc vào hàng đợi có kiểm soát theo hợp đồng. Không giữ request vô hạn và cũng không tạo một lần xử lý mới không liên quan chỉ để “thử thêm”.

## 12. Retry storm và cascading failure

Một service downstream chậm khiến client timeout. Client retry làm downstream nhận thêm việc, càng chậm, dẫn đến thêm timeout và retry.

~~~mermaid
flowchart TD
    SLOW["Downstream chậm"] --> TIMEOUT["Timeout tăng"]
    TIMEOUT --> RETRY["Client / proxy / service retry"]
    RETRY --> LOAD["Tải downstream tăng"]
    LOAD --> SLOW
~~~

Đây là **vòng phản hồi dương** nguy hiểm.

### 12.1. Khuếch đại qua nhiều tầng

Giả sử:

~~~text
API Gateway retry tối đa 3 attempts
Service A retry tối đa 3 attempts
Service B retry tối đa 3 attempts
~~~

Trong trường hợp xấu, một request gốc có thể dẫn tới tới **3 × 3 × 3 = 27 lần gọi ở tầng trong cùng**, nếu các tầng đều retry độc lập và đường đi phù hợp.

### 12.2. Chọn một tầng chịu trách nhiệm retry

Khi có thể, hãy điều phối retry ở tầng có đủ thông tin về **deadline, tính an toàn và ngữ cảnh nghiệp vụ**, thay vì để mọi tầng cùng retry tùy ý.

### 12.3. Các cơ chế bổ trợ

- Rate limiting.
- Circuit breaker.
- Bulkhead/cách ly pool.
- Bounded queue.
- Admission control.
- Backoff + jitter.
- Deadline propagation.
- Retry budget.
- Load shedding khi quá tải.

### 12.4. Bất đồng bộ không loại bỏ vòng lặp quá tải

Một queue chứa vô hạn task chờ retry vẫn có thể làm đầy RAM, dù event loop không bị chặn trong lúc chờ timer.

## 13. Circuit breaker và bulkhead

**Circuit breaker** tránh liên tục gọi một dependency đang lỗi nghiêm trọng trong thời gian ngắn, theo trạng thái và chính sách đã định.

~~~text
CLOSED: cho phép request đi qua
   |
   | lỗi/tải vượt ngưỡng
   v
OPEN: từ chối nhanh / fallback theo chính sách
   |
   | sau một khoảng thử nghiệm
   v
HALF-OPEN: cho số ít probe
   |
   +--> phục hồi -> CLOSED
   +--> tiếp tục lỗi -> OPEN
~~~

### 13.1. Circuit breaker khác retry

Retry cố thử lại một operation. Circuit breaker có thể **ngăn nhiều lần thử** để bảo vệ hệ thống.

### 13.2. Bulkhead

Bulkhead phân chia tài nguyên theo dependency hoặc loại công việc, ví dụ **một connection pool riêng** cho payment, một pool cho search, nhằm tránh search bị chậm làm cạn toàn bộ tài nguyên của payment.

### 13.3. Không tự suy OPEN nghĩa backend đã chết

Circuit breaker dựa trên tín hiệu lỗi/latency và chính sách, có thể có false positives. Nó cần metrics, probe và khả năng phục hồi.

### 13.4. Fallback cũng cần đúng dữ liệu

Trả dữ liệu cache cũ có thể hợp lệ cho danh sách khóa học công khai, nhưng không phù hợp để quyết định số dư thanh toán nếu yêu cầu tính nhất quán cao.

## 14. Thao tác lũy đẳng (idempotent operation) là gì?

Trong toán học, một phép biến đổi \(f\) gọi là **lũy đẳng** khi:

\[
f(f(x))=f(x).
\]

Ví dụ phép đặt một cờ thành **true**:

~~~text
Trạng thái ban đầu: false
Đặt true lần 1 -> true
Đặt true lần 2 -> true
Đặt true lần 3 -> true
~~~

Sau lần đầu, áp dụng lại cùng phép đặt không thay đổi trạng thái đích.

### 14.1. Ví dụ không lũy đẳng

Phép tăng bộ đếm:

\[
g(x)=x+1
\]

cho:

\[
g(g(x))=x+2\neq x+1=g(x).
\]

Nếu một yêu cầu **tăng điểm thưởng thêm 10** bị thực hiện hai lần, kết quả khác một lần.

### 14.2. Phạm vi phải được xác định

Lũy đẳng theo **trạng thái nào** và **hiệu ứng nào**?

- Đặt profile.theme = dark hai lần có thể lũy đẳng về field theme.
- Hai lần gửi email xác nhận vẫn tạo hai email, nếu hoạt động gửi không được dedup.
- Hai lần gọi GET có thể ghi hai dòng access log, nhưng ngữ nghĩa HTTP method vẫn safe/idempotent theo phạm vi hiệu ứng được yêu cầu.

### 14.3. Lũy đẳng không phải bất biến kết quả trả về

Lần đầu DELETE một tài nguyên có thể trả 204, lần thứ hai trả 404. Điều đó không nhất thiết vi phạm tính lũy đẳng vì **hiệu ứng mong muốn trên trạng thái tài nguyên** sau các lần có thể giống nhau.

## 15. Idempotent, safe và exactly-once khác nhau

| Thuộc tính | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Safe** | Client có chủ đích yêu cầu một thao tác không thay đổi trạng thái nghiệp vụ không? | HTTP GET thông thường |
| **Idempotent** | Lặp cùng thao tác có cùng hiệu ứng dự kiến như một lần không? | PUT đặt trạng thái tài nguyên |
| **At-most-once** | Operation được thực hiện tối đa một lần theo phạm vi đã định? | Dedup từ chối request trùng |
| **At-least-once** | Operation được thử/giao cho bên xử lý cho tới khi được ghi nhận, có thể trùng? | Broker redelivery theo hợp đồng |
| **Effectively-once** | Dù có retry/redelivery, hiệu ứng nghiệp vụ được bảo vệ để không lặp? | Unique key + transaction + dedup |

### 15.1. Safe kéo theo idempotent theo ngữ nghĩa HTTP phổ biến

Một GET đúng chuẩn không yêu cầu thay đổi trạng thái nghiệp vụ, nên lặp nó thường không yêu cầu tác dụng phụ bổ sung. Tuy nhiên kết quả GET **có thể khác nhau theo thời gian** khi dữ liệu thay đổi.

### 15.2. Idempotent không đồng nghĩa chỉ thực thi code đúng một lần

Một PUT idempotent có thể được server xử lý nhiều lần; thứ không đổi là **hiệu ứng dự kiến** sau những lần lặp cùng request.

### 15.3. At-most-once có thể làm mất công việc

Nếu hệ thống đánh dấu operation “đã xử lý” trước khi thực hiện side effect, rồi crash, lần thử lại có thể bị từ chối dù tác dụng phụ chưa xảy ra.

### 15.4. At-least-once có nguy cơ lặp

Nếu worker xử lý xong nhưng crash trước acknowledgment, broker có thể giao lại message, khiến worker khác xử lý thêm một lần. Consumer cần idempotency nếu nghiệp vụ không cho phép nhân đôi.

## 16. Ngữ nghĩa HTTP method và retry

Các method HTTP có những bảo đảm theo ý nghĩa giao thức:

| Method | Safe? | Idempotent theo ngữ nghĩa? | Lưu ý retry |
| --- | --- | --- | --- |
| **GET** | Có | Có | Retry có giới hạn nếu lỗi tạm thời |
| **HEAD** | Có | Có | Giống nguyên tắc GET về tác dụng phụ được yêu cầu |
| **OPTIONS** | Có | Có | Không dùng để gây side effect nghiệp vụ |
| **PUT** | Không | Có | Cần đúng hợp đồng representation/preconditions |
| **DELETE** | Không | Có | Status có thể khác theo lần gọi |
| **POST** | Không | Không được bảo đảm chung | Cần thiết kế idempotency cho thao tác ghi |
| **PATCH** | Không | Không được bảo đảm chung | Tùy semantics của patch |

### 16.1. Không làm GET có tác dụng xóa dữ liệu

Nếu một GET /delete-account thực sự xóa tài khoản, đó là thiết kế sai với ngữ nghĩa safe. Browser, crawler hoặc cache có thể truy cập GET mà người dùng không định thực hiện hành động xóa.

### 16.2. PUT không giải quyết xung đột giữa người dùng

Hai client cùng PUT hai representation **khác nhau** có thể ghi đè nhau. Tính lũy đẳng chỉ nói về **cùng một yêu cầu**, không tự ngăn lost update giữa các yêu cầu khác nhau. Dùng If-Match/version khi cần.

### 16.3. POST có thể được làm idempotent ở tầng ứng dụng

POST /orders với cùng idempotency key có thể được thiết kế để trả lại kết quả của cùng một operation, thay vì tạo order mới khi retry.

### 16.4. Không lạm dụng retry proxy

HTTP client/proxy có thể retry một số request theo cấu hình. Phải đảm bảo **route thực tế**, auth, tải, semantics và idempotency nhất quán; không cấu hình proxy “retry mọi POST” tùy tiện.

## 17. Idempotency key: nhận diện cùng một ý định

**Idempotency key** là một định danh mà client gửi để server nhận ra **những request được lặp lại nhằm thực hiện cùng một thao tác nghiệp vụ**.

Ví dụ minh họa (rút gọn framing HTTP để dễ đọc):

~~~http
POST /api/enrollments HTTP/1.1
Host: learning.example
Authorization: Bearer <token>
Idempotency-Key: e7cfa9f2-6311-40b7-88e2-9a76d2a18902
Content-Type: application/json

{"courseId":42}
~~~

### 17.1. Nguyên tắc quan trọng

- **Một ý định nghiệp vụ → một key**, được tái sử dụng trong mọi lần retry của ý định đó.
- **Ý định mới → key mới**.
- Client nên tạo key với độ ngẫu nhiên/không trùng phù hợp, chẳng hạn UUID v4.
- Server phải thực thi dedup; **chỉ gửi một header không tự tạo lũy đẳng**.

### 17.2. Key không phải mật khẩu

Nó là định danh operation. Dù khó đoán, nó **không thay authentication hoặc authorization**.

### 17.3. Key phải gắn với đúng phạm vi

Có thể dùng tổ hợp:

~~~text
(tenant_id, authenticated_subject, operation_type, idempotency_key)
~~~

Để tránh vô tình xung đột giữa các tenant hoặc các endpoint có ý nghĩa khác nhau. Cách chọn phụ thuộc hợp đồng API.

### 17.4. Tránh dùng lại key cho dữ liệu khác

Nếu cùng key được gửi với payload khác, server nên từ chối bằng một lỗi xung đột rõ ràng, thay vì thực hiện một operation mới hoặc trả kết quả sai.

## 18. Fingerprint payload và quy tắc cùng thao tác

Một idempotency record có thể lưu:

| Field | Ý nghĩa |
| --- | --- |
| **scope** | Tenant/user/operation thuộc phạm vi dedup |
| **key** | Định danh do client chọn |
| **request_fingerprint** | Mô tả/hash dữ liệu đầu vào đã chuẩn hóa |
| **status** | IN_PROGRESS, SUCCEEDED, FAILED_FINAL... |
| **resource_id** | Tài nguyên đã được tạo nếu có |
| **response_status/body** | Kết quả cần replay theo hợp đồng |
| **created_at/expires_at** | Vòng đời record |
| **version/owner** | Thông tin điều phối khi có nhiều worker |

### 18.1. Vì sao fingerprint?

Nếu client gửi:

~~~text
Key K, courseId 42  -> đã tạo enrollment 981
Key K, courseId 99  -> không được biến thành enrollment 982
~~~

Fingerprint giúp phát hiện cùng key nhưng **nội dung không đại diện cho cùng ý định**.

### 18.2. Không hash raw JSON một cách vô thức

Hai object JSON có cùng nghĩa có thể serialize với thứ tự field hoặc khoảng trắng khác nhau. Hợp đồng phải quyết định:

- So sánh **raw bytes** hay representation được chuẩn hóa.
- Những trường nào thuộc identity của operation.
- Kiểu dữ liệu, số, Unicode, thứ tự mảng được xử lý ra sao.
- Các trường metadata không ảnh hưởng nghiệp vụ có được bỏ qua không.

### 18.3. Hash không thay validate

Server vẫn phải xác thực, phân quyền và kiểm tra schema. Fingerprint không bảo vệ trước payload độc hại hoặc một request có key được đoán ra.

### 18.4. Không dùng key làm khóa phân quyền

Nếu attacker biết key và gọi endpoint của người khác, server vẫn phải kiểm tra scope/authorization. Không được replay response nhạy cảm chỉ vì key trùng.

## 19. Vì sao kiểm tra key rồi mới insert vẫn có race?

Một triển khai ngây thơ:

~~~text
if not EXISTS(idempotency_key):
    tạo order
    lưu idempotency_key
~~~

Hai request cùng key K đến đồng thời:

~~~text
Request A                       Request B
---------                       ---------
SELECT key K -> chưa có
                                SELECT key K -> chưa có
Tạo order #101
                                Tạo order #102
INSERT key K
                                INSERT key K (có thể lỗi unique)
~~~

Nếu **order #102 đã được tạo hoặc thanh toán trước khi insert key thất bại**, chỉ có unique constraint trên bảng dedup **không tự đảo ngược mọi side effect**.

### 19.1. Lỗi TOCTOU

Đây là trường hợp **time-of-check to time-of-use**: trạng thái có thể thay đổi giữa bước kiểm tra và bước sử dụng.

### 19.2. Cơ chế bảo vệ

- **Unique constraint** trên key trong phạm vi đã định.
- **Transaction** bao trùm cả xác nhận quyền sở hữu key lẫn thay đổi nghiệp vụ cần nguyên tử.
- Điều phối request đang xử lý để request trùng **đợi, nhận trạng thái đang chạy hoặc nhận kết quả cuối**.
- Nếu có nhiều dịch vụ/side effects, cần **outbox/workflow** phù hợp thay vì giả định một database transaction bao trọn mạng.

### 19.3. Lock trong một process không đủ

Hai API instances ở hai máy có thể có hai mutex riêng. **Ràng buộc phải được thực thi tại nơi dữ liệu chung có thẩm quyền**, ví dụ DB transaction và unique constraint.

### 19.4. Kiểm tra trước trên cache là một tối ưu, không phải nguồn bảo đảm duy nhất

Một Redis cache có thể giúp giảm truy vấn, nhưng nếu idempotency record ở cache bị evict hoặc mất đồng bộ, duplicate vẫn có thể được xử lý. Độ bền và tính nguyên tử của tầng quyết định phải phù hợp yêu cầu.

## 20. Một state machine cho idempotency record

Một thiết kế phức tạp hơn có thể cần state machine:

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> IN_PROGRESS: Tạo record + nhận quyền xử lý
    IN_PROGRESS --> SUCCEEDED: Hiệu ứng và kết quả đã commit
    IN_PROGRESS --> FAILED_FINAL: Lỗi kết thúc theo hợp đồng
    IN_PROGRESS --> RECOVERY_REQUIRED: Lease hết / không rõ kết quả
    RECOVERY_REQUIRED --> IN_PROGRESS: Xác minh rồi nhận quyền lại
    SUCCEEDED --> [*]
    FAILED_FINAL --> [*]
~~~

### 20.1. Không nhất thiết lưu tất cả các trạng thái

Với thao tác hoàn toàn nằm trong **một transaction database**, có thể tạo hiệu ứng và lưu kết quả trong **cùng transaction**, nên những request trùng chưa commit chỉ cần chờ theo cơ chế khóa/unique. Không nhất thiết có bản ghi IN_PROGRESS được commit riêng.

### 20.2. Khi cần IN_PROGRESS

Nếu tác vụ kéo dài hàng phút hoặc cần đi qua nhiều dịch vụ, có thể cần trạng thái đang chạy, lease/owner và endpoint tra cứu.

### 20.3. Không đánh dấu SUCCEEDED trước khi commit hiệu ứng

Nếu ghi trạng thái thành công trước khi ghi enrollment/payment rồi crash, lần retry có thể nhận “đã thành công” dù hiệu ứng chưa xảy ra.

### 20.4. Không tự động reset sau mỗi timeout

Một worker bị chậm có thể còn đang làm. Chuyển IN_PROGRESS thành NEW rồi cho worker khác chạy mà không có fencing/version có thể tạo **hai worker cùng có quyền**.

## 21. Kết quả cần replay khi request trùng

Một API tạo order lần đầu có thể trả:

~~~http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /orders/981

{"orderId":981,"status":"created"}
~~~

Lần retry với **cùng key và cùng payload** nên theo hợp đồng được xử lý như cùng ý định, ví dụ trả lại thông tin tài nguyên #981 thay vì tạo order #982.

### 21.1. Replaying the response

Một số hệ thống lưu **status code + response body + metadata** để trả lại cùng kết quả lần đầu cho retry.

### 21.2. Không phải mọi API phải trả chính xác cùng bytes

Có API trả **201** lần đầu rồi **200** cùng resource hiện có khi retry; cũng có API replay nguyên status/response. Điều quan trọng là **công bố rõ hợp đồng** và bảo đảm không lặp side effect.

### 21.3. Cần chú ý thông tin nhạy cảm

Không replay một response nhạy cảm nếu caller hiện tại không còn quyền. Idempotency record phải được kiểm tra đúng **scope và authorization**.

### 21.4. Tải lại trạng thái sau crash

Nếu response đã commit cùng dữ liệu nghiệp vụ, một instance API mới có thể truy vấn DB để trả kết quả cho cùng key. Không phụ thuộc vào RAM của instance cũ.

## 22. Một giao dịch tạo order và lưu kết quả

Mô hình một database:

~~~text
BEGIN TRANSACTION
  Kiểm tra/nhận quyền sở hữu idempotency key
  Xác nhận key không xung đột payload
  Tạo order
  Lưu idempotency result -> order_id, response
COMMIT
~~~

### 22.1. Điểm quyết định

Cơ chế sở hữu key và cập nhật order phải **nguyên tử đối với phạm vi dữ liệu**. Khi transaction commit, cả order và idempotency record xuất hiện; khi rollback, cả hai không được xác nhận thành công.

### 22.2. Unique constraint

~~~sql
CREATE TABLE request_results (
    tenant_id BIGINT NOT NULL,
    operation TEXT NOT NULL,
    request_key TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    response_status INTEGER NOT NULL,
    response_body JSONB NOT NULL,
    PRIMARY KEY (tenant_id, operation, request_key)
);
~~~

Đây là ví dụ PostgreSQL cấu trúc dedup. Nó không tự cung cấp quy trình lock hoặc workflow hoàn chỉnh; application phải quản lý transaction và các điều kiện nghiệp vụ.

### 22.3. SQL transaction không bao gồm email hoặc network call

Một transaction PostgreSQL không tự bao trùm **dịch vụ thanh toán bên ngoài**, email hoặc message broker nếu không có giao thức giao dịch/hòa giải bổ sung.

### 22.4. Đừng giữ transaction mở khi chờ external API chậm

Giữ DB lock nhiều giây trong khi gọi mạng có thể gây contention, tăng timeout và làm retry tệ hơn. Cân nhắc **workflow có trạng thái, outbox, external idempotency keys và reconciliation**.

## 23. Ví dụ Python + SQLite: một ý định tạo đúng một order

Ví dụ dưới đây cố ý giới hạn **side effect trong một database SQLite dạng tệp** để người học có thể quan sát quan hệ giữa **key, transaction và response replay** mà không cần dịch vụ ngoài.

- Một order được nhận diện bằng khóa yêu cầu \((tenant\_id, idempotency\_key)\) trong phạm vi endpoint tạo order.
- **BEGIN IMMEDIATE** làm giao dịch nhận quyền ghi sớm theo cơ chế SQLite, để các writer cùng database không cùng chạy nhánh tạo order thiếu phối hợp.
- **PRIMARY KEY** trên bản ghi kết quả là chốt bảo vệ dữ liệu.
- Order và kết quả dedup được **COMMIT trong cùng transaction**.
- Ví dụ dùng tệp **orders_demo.sqlite3** trong thư mục người dùng chọn khi chạy; **không chạy vào database production**.

~~~python
import hashlib
import json
import sqlite3
from pathlib import Path

DB_PATH = Path("orders_demo.sqlite3")

def connect():
    connection = sqlite3.connect(
        DB_PATH,
        timeout=5.0,
        isolation_level=None,
    )
    return connection

def initialize():
    connection = connect()
    try:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS orders (
                order_id INTEGER PRIMARY KEY AUTOINCREMENT,
                tenant_id TEXT NOT NULL,
                course_id INTEGER NOT NULL
            );

            CREATE TABLE IF NOT EXISTS idempotency_results (
                tenant_id TEXT NOT NULL,
                request_key TEXT NOT NULL,
                fingerprint TEXT NOT NULL,
                response_status INTEGER NOT NULL,
                response_json TEXT NOT NULL,
                PRIMARY KEY (tenant_id, request_key)
            );
        """)
    finally:
        connection.close()

def create_order(tenant_id, request_key, course_id):
    if not isinstance(tenant_id, str) or not tenant_id:
        raise ValueError("tenant_id khong hop le")
    if not isinstance(request_key, str) or not request_key:
        raise ValueError("request_key khong hop le")
    if type(course_id) is not int or course_id <= 0:
        raise ValueError("course_id phai la so nguyen duong")

    canonical = json.dumps(
        {"course_id": course_id},
        sort_keys=True,
        separators=(",", ":"),
    )
    fingerprint = hashlib.sha256(
        canonical.encode("utf-8")
    ).hexdigest()

    connection = connect()
    try:
        connection.execute("BEGIN IMMEDIATE")

        existing = connection.execute(
            """
            SELECT fingerprint, response_status, response_json
            FROM idempotency_results
            WHERE tenant_id = ? AND request_key = ?
            """,
            (tenant_id, request_key),
        ).fetchone()

        if existing is not None:
            saved_fingerprint, saved_status, saved_json = existing
            connection.execute("COMMIT")

            if saved_fingerprint != fingerprint:
                return 409, {"error": "key_reused_with_different_payload"}

            return saved_status, json.loads(saved_json)

        cursor = connection.execute(
            """
            INSERT INTO orders (tenant_id, course_id)
            VALUES (?, ?)
            """,
            (tenant_id, course_id),
        )
        response = {
            "order_id": cursor.lastrowid,
            "course_id": course_id,
            "status": "created",
        }
        response_json = json.dumps(
            response, sort_keys=True, separators=(",", ":")
        )

        connection.execute(
            """
            INSERT INTO idempotency_results (
                tenant_id, request_key,
                fingerprint, response_status, response_json
            )
            VALUES (?, ?, ?, ?, ?)
            """,
            (tenant_id, request_key, fingerprint, 201, response_json),
        )

        connection.execute("COMMIT")
        return 201, response

    except Exception:
        if connection.in_transaction:
            connection.execute("ROLLBACK")
        raise
    finally:
        connection.close()

if __name__ == "__main__":
    initialize()

    first = create_order("tenant-A", "request-001", 42)
    retry = create_order("tenant-A", "request-001", 42)
    conflict = create_order("tenant-A", "request-001", 99)
    next_order = create_order("tenant-A", "request-002", 42)

    print(first)
    print(retry)
    print(conflict)
    print(next_order)
~~~

### 23.1. Kết quả dự kiến

~~~text
(201, {'order_id': N, 'course_id': 42, 'status': 'created'})
(201, {'order_id': N, 'course_id': 42, 'status': 'created'})
(409, {'error': 'key_reused_with_different_payload'})
(201, {'order_id': M, 'course_id': 42, 'status': 'created'})
~~~

Ở đây **N** là cùng một order ID của lần đầu và lần retry; **M** là một ID mới khác N. Giá trị số phụ thuộc dữ liệu đã có trong tệp nên không nên khẳng định N luôn bằng 1.

### 23.2. Vì sao BEGIN IMMEDIATE?

SQLite giới hạn đồng thời writer bằng cơ chế khóa trên database file. BEGIN IMMEDIATE yêu cầu quyền giao dịch ghi sớm theo quy định, giúp **đọc key rồi tạo order** được thực hiện trong phạm vi writer coordination của cùng database.

### 23.3. Transaction bảo vệ điều gì?

Nếu ứng dụng crash **trước COMMIT**, thay đổi chưa commit bị rollback theo recovery semantics phù hợp. Nếu crash **sau COMMIT nhưng trước khi client nhận response**, retry với cùng key đọc **response_json** đã lưu.

### 23.4. Tại sao fingerprint nằm trong cùng bản ghi?

Để phân biệt **một retry hợp lệ** với **một yêu cầu mới cố tái sử dụng key nhưng thay course_id**.

### 23.5. Vì sao idempotency_results không có thời hạn trong demo?

Ví dụ tập trung vào nguyên tắc giao dịch và replay. Production cần quy tắc retention/expiry và chống tái sử dụng key sau expiry; không nên xóa bản ghi bừa bãi nếu tác dụng phụ nghiệp vụ vẫn có thể bị thực thi lại.

### 23.6. Giới hạn rất quan trọng

- Đây **không phải payment gateway** và không gửi email.
- Không có authentication/authorization; tenant_id trong demo là tham số để minh họa scope, **không được tin chuỗi tenant_id từ caller production**.
- Không có giới hạn tốc độ, HTTP layer, timeout toàn API hoặc xử lý lỗi khóa SQLite chi tiết.
- SQLite file chỉ minh họa trên môi trường lưu trữ được hỗ trợ; không giả định **một tệp SQLite trên mạng** thay cho database phân tán.
- Cần kiểm tra chính sách durability của OS/filesystem/DBMS cho yêu cầu thực tế.

## 24. Điều gì xảy ra khi request trùng đến cùng lúc?

Hai client A và B cùng gửi key K.

### 24.1. Nếu hiệu ứng nằm trong một DB transaction

Cơ chế khóa/unique của DB có thể làm một request **nhận quyền**, còn request kia **chờ, gặp conflict hoặc đọc lại kết quả** sau khi request đầu commit.

### 24.2. Chính sách phản hồi

| Tình trạng record | Hành vi có thể chọn |
| --- | --- |
| Chưa có | Nhận quyền thực hiện |
| Đang chạy | Đợi có hạn, trả 202/409 theo hợp đồng hoặc yêu cầu tra trạng thái |
| Thành công | Replay kết quả cùng operation |
| Lỗi kết thúc | Replay lỗi cuối hoặc chính sách đã công bố |
| Không rõ do worker crash | Recovery/reconciliation theo lease/version |
| Key trùng, fingerprint khác | Trả conflict, không thực hiện operation mới |

Không có **một status HTTP bắt buộc duy nhất** cho tất cả thiết kế; hợp đồng API phải nhất quán và client hiểu được.

### 24.3. Race khi chỉ kiểm tra cache

Hai instance có thể cùng thấy cache miss. Nếu không có unique/transaction ở tầng authoritative, vẫn có thể tạo hai order.

### 24.4. Đợi lock cũng phải có deadline

Một request trùng có thể đang chờ người giữ lock. Không nên để hàng nghìn request trùng **giữ vô hạn kết nối hoặc thread**; dùng timeout/admission control và khả năng tra lại operation.

## 25. Chi phí và vòng đời idempotency key

Lưu kết quả cho mọi request có thể tạo một bảng lớn.

### 25.1. Những yếu tố cần xác định

- TTL cho từng loại operation.
- Mốc thời gian không được tái sử dụng key.
- Dung lượng row/response cần lưu.
- Chỉ số/unique index.
- Chính sách xóa hoặc archive.
- Phạm vi tenant.
- Khả năng một request cũ còn **in-flight** khi record hết hạn.

### 25.2. Xóa key quá sớm có thể gây duplicate

Nếu client retry sau 24 giờ nhưng server đã xóa record từ sau một giờ, server có thể coi request là mới và tạo side effect lần thứ hai.

### 25.3. Retention phải khớp hợp đồng

Ví dụ hệ thống có thể công bố: **giữ key 72 giờ**, client không retry sau thời hạn đó mà chuyển sang kiểm tra trạng thái bằng business ID. Con số chỉ là ví dụ; cần chọn theo rủi ro nghiệp vụ, yêu cầu pháp lý và khả năng lưu trữ.

### 25.4. Không lưu response nhạy cảm vô thời hạn

Một response chứa thông tin cá nhân có thể cần mã hóa, giới hạn truy cập và retention phù hợp. Có thể lưu **resource ID + trạng thái** thay vì raw full response nếu API hỗ trợ dựng lại kết quả an toàn.

## 26. Business key và idempotency key

Hai loại định danh có mục tiêu liên quan nhưng khác nhau.

| Loại key | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Idempotency key** | Cùng một ý định request được retry | UUID do client tạo cho lần bấm |
| **Business unique key** | Một thực thể nghiệp vụ không được trùng | (student_id, course_id) active enrollment |
| **Resource ID** | Định danh một bản ghi đã tạo | enrollment_id=981 |
| **Message ID** | Định danh một message/event | event-123 |
| **Version/ETag** | Biểu diễn phiên bản/tính mới | profile-v7 |

### 26.1. Unique business constraint bổ trợ dedup

Ngay cả khi client dùng key mới do thao tác sai, một unique constraint như **không có hai enrollment active cùng student/course** vẫn có thể bảo vệ bất biến.

### 26.2. Business uniqueness không thay mọi idempotency

Một người học có thể hợp lệ thanh toán hai lần cho **hai đơn hàng khác nhau**. Nếu chỉ unique theo user, hệ thống có thể chặn những giao dịch hợp lệ. Idempotency key phân biệt **hai ý định độc lập** với **retry của một ý định**.

### 26.3. Composite identity

Khi nhiều tenant cùng có order_id=42, key nghiệp vụ có thể cần tenant_id trong ràng buộc. Tránh đưa toàn hệ thống về một chuỗi định danh không có scope rõ.

### 26.4. Khóa không phải quyền

Dù resource ID và idempotency key rất khó đoán, mọi truy vấn/response vẫn cần authorization đúng.

## 27. Thứ tự xử lý và thao tác lũy đẳng

Idempotency không tự giải quyết **thứ tự** của nhiều ý định khác nhau.

Giả sử:

~~~text
Request A: đặt profile.name = "Lan"
Request B: đặt profile.name = "Minh"
B hoàn tất trước, A retry đến sau
~~~

Mỗi phép “đặt tên thành giá trị X” riêng có thể lũy đẳng, nhưng **retry của A có thể ghi đè thay đổi mới hơn từ B**.

### 27.1. Giải pháp cần version

~~~http
PUT /api/profiles/42 HTTP/1.1
If-Match: "profile-v7"
Content-Type: application/json

{"displayName":"Lan"}
~~~

Nếu representation đã đổi sang v8, server kiểm tra precondition và có thể trả **412 Precondition Failed** thay vì ghi đè.

### 27.2. Lũy đẳng chỉ là một chiều của tính đúng

Cần kết hợp:

- Idempotency cho cùng operation.
- Concurrency control cho **những operation khác nhau**.
- Ordering/versioning cho cập nhật phụ thuộc thời gian.
- Business validation cho bất biến.
- Authorization cho quyền.

### 27.3. Không dùng timestamp client làm thứ tự có thẩm quyền duy nhất

Đồng hồ thiết bị người dùng có thể lệch. Đối với version của dữ liệu, dùng phiên bản server/DB hoặc cơ chế đồng bộ phù hợp.

## 28. Optimistic concurrency và compare-and-swap

Một cách bảo vệ phiên bản khi nhiều client cập nhật là **optimistic concurrency control**.

Ví dụ PostgreSQL:

~~~sql
UPDATE profiles
SET display_name = $1,
    version = version + 1
WHERE id = $2
  AND version = $3
RETURNING id, version;
~~~

Nếu affected rows = 0, có thể profile không còn ở version được kỳ vọng hoặc ID không tồn tại; phải phân biệt theo API.

### 28.1. Lợi ích

Một cập nhật được áp dụng chỉ khi **trạng thái hiện tại khớp điều kiện kỳ vọng**. Đây là một dạng compare-and-set ở DB.

### 28.2. Retry phải đọc lại trạng thái

Khi version mismatch, client không nên cứ gửi lại cùng version cũ vô hạn. Cần đọc bản hiện tại và quyết định **merge, ghi đè có xác nhận hoặc báo conflict**.

### 28.3. Không đồng nhất CAS CPU với transaction DB

CPU atomic CAS xử lý một đối tượng bộ nhớ theo memory model; SQL conditional UPDATE được DBMS kiểm soát qua transaction và locking. Ý tưởng cùng là điều kiện nguyên tử, nhưng phạm vi và cơ chế khác.

### 28.4. Idempotency key vẫn có giá trị

Nếu client gửi một lệnh ghi qua mạng mà không thấy response, cần biết lệnh đã được áp dụng chưa. Versioning ngăn ghi đè dữ liệu mới, còn idempotency giúp nhận ra retry của cùng operation.

## 29. Message broker và at-least-once delivery

Một worker xử lý message:

~~~mermaid
sequenceDiagram
    participant B as Broker
    participant W as Worker
    participant D as Database
    B->>W: Giao event E
    W->>D: Ghi tác dụng phụ + COMMIT
    D-->>W: Thành công
    Note over B,W: Worker crash trước ACK
    B->>W: Giao lại event E
    Note over W: Nếu không dedup, có thể ghi lại lần nữa
~~~

### 29.1. Acknowledgment không hoàn toàn tương đương commit DB

ACK xác nhận với broker rằng worker đã xử lý theo quy trình của broker. Transaction DB có thể đã commit trước ACK. Hai hệ thống không tự có **một giao dịch nguyên tử chung**.

### 29.2. Redelivery là bình thường trong at-least-once

Nhiều hệ thống queue ưu tiên tránh mất message khi worker crash, nên có thể phát lại message chưa được ACK. Consumer phải chấp nhận **duplicate delivery**.

### 29.3. Xử lý idempotent

Consumer có thể lưu **message_id/event_id** đã áp dụng và business effect trong một transaction.

### 29.4. Cẩn thận message ID

Một message được gửi lại phải giữ **cùng identity** theo hợp đồng. Nếu producer tạo ID mới mỗi retry của cùng business event, dedup theo message_id đơn thuần không còn đủ.

## 30. Inbox dedup: lưu event ID cùng transaction

Ví dụ mô hình PostgreSQL:

~~~sql
CREATE TABLE processed_events (
    consumer_name TEXT NOT NULL,
    event_id TEXT NOT NULL,
    processed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (consumer_name, event_id)
);
~~~

Consumer muốn áp dụng event **E** một lần cho bảng local:

~~~text
BEGIN
  INSERT processed_events(consumer_name, event_id)
    ON CONFLICT DO NOTHING
  Nếu INSERT không tạo hàng:
    biết event đã được đánh dấu xử lý
  Nếu INSERT tạo hàng:
    áp dụng thay đổi nghiệp vụ trong cùng transaction
COMMIT
ACK broker sau commit
~~~

### 30.1. Vì sao processed_events phải cùng transaction với side effect?

Nếu đánh dấu đã xử lý rồi commit, sau đó mới sửa bảng nghiệp vụ và crash, message có thể bị coi là đã xử lý dù hiệu ứng không diễn ra.

Nếu sửa nghiệp vụ rồi commit, sau đó mới đánh dấu processed và crash, redelivery có thể lặp hiệu ứng.

**Cùng transaction** giúp ngăn khoảng trống cho những hiệu ứng nằm trong cùng DB.

### 30.2. Pseudocode có thể dựa vào affected rows

~~~sql
INSERT INTO processed_events (consumer_name, event_id)
VALUES ($1, $2)
ON CONFLICT DO NOTHING
RETURNING event_id;
~~~

Nếu không có hàng trả về, một event với key ấy đã tồn tại. Nhánh này phải được xử lý đúng **scope và version**.

### 30.3. Không bao gồm side effect ngoài DB

Gửi email hoặc gọi một API khác không được tự động rollback cùng transaction local. Cần thêm outbox, workflow hoặc idempotency ở downstream.

### 30.4. Thời gian giữ inbox records

Nếu xóa processed_events sau một ngày nhưng broker phát lại event cũ sau hai ngày, consumer có thể áp dụng lại. Retention phải tương thích với **redelivery window** và chính sách nguồn.

## 31. Transactional outbox: giữ sự kiện cùng dữ liệu nghiệp vụ

Khi service phải vừa **thay đổi DB** vừa **phát event**, một mẫu phổ biến là **transactional outbox**.

~~~mermaid
sequenceDiagram
    participant A as Application
    participant D as Database
    participant W as Outbox worker
    participant B as Message broker
    A->>D: BEGIN, ghi order và outbox event
    D-->>A: COMMIT thành công
    W->>D: Đọc event chưa gửi
    W->>B: Publish event
    B-->>W: ACK
    W->>D: Đánh dấu đã gửi
~~~

### 31.1. Điểm bảo đảm được cải thiện

Thay vì commit order rồi gọi broker trực tiếp, service **lưu event cần phát cùng transaction với order**. Nếu process crash sau commit, một worker khác vẫn tìm thấy outbox record để tiếp tục.

### 31.2. Outbox không mặc nhiên exactly once

Nếu worker publish event thành công nhưng crash trước khi đánh dấu đã gửi, nó có thể publish lại. Consumer vẫn cần dedup/idempotency.

### 31.3. Cấu trúc bảng minh họa

~~~sql
CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    aggregate_type TEXT NOT NULL,
    aggregate_id TEXT NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    sent_at TIMESTAMPTZ
);
~~~

### 31.4. Không giữ transaction khóa lâu trong lúc gọi broker

Worker thường claim/đọc một batch nhỏ theo cơ chế đồng bộ phù hợp, gửi ra ngoài, rồi cập nhật trạng thái. Cần xử lý **claim timeout, retry, lease và nhiều worker cạnh tranh**.

### 31.5. Outbox là sự chuyển đổi chỗ giữ backlog

Nếu broker bị lỗi nhiều ngày, outbox có thể tăng. Cần đo **oldest event age, số event tồn đọng, disk budget và retry policy**.

## 32. Exactly-once: diễn giải đúng theo phạm vi

Cụm từ **“exactly once”** thường gây nhầm lẫn vì có thể nói về những thứ khác nhau:

- Broker xử lý một record trong một transaction nội bộ.
- Consumer đọc một message đúng một lần theo một cơ chế cụ thể.
- DB ghi một row một lần.
- Một khoản tiền bị trừ đúng một lần.
- Người dùng chỉ nhận một email.
- Một external side effect xảy ra đúng một lần xuyên nhiều dịch vụ.

### 32.1. “Exactly once” ở tầng streaming không tự bảo đảm mọi side effect ngoài hệ thống

Một framework streaming có thể cung cấp **exactly-once processing** trong phạm vi broker/state store/transaction được hỗ trợ. Nhưng nếu handler gửi email qua dịch vụ ngoài không tham gia giao thức ấy, email vẫn có thể bị gửi hai lần khi retry.

### 32.2. Điều có thể đạt trong thực hành

Sử dụng **at-least-once delivery + idempotent effects**, một hệ thống có thể đạt hành vi người dùng quan sát như một lần cho **một effect có khóa định danh và nguồn trạng thái authoritative**.

### 32.3. Các giả định phải được nêu rõ

- Dedup state bền vững.
- Unique constraints/transactions đúng.
- Cùng operation identity qua retry.
- Retention đủ dài.
- Tác dụng phụ được kiểm soát hoặc downstream cũng hỗ trợ idempotency.
- Có xử lý trạng thái không rõ/reconciliation.

### 32.4. Không hứa tuyệt đối trong mọi tình huống

Nếu hai hệ thống độc lập không có transaction chung, một tiến trình có thể crash ở khoảng giữa và không thể quan sát tức thời trạng thái của bên kia. Thiết kế thường cần **truy vấn lại, hòa giải, retry và idempotency**, không chỉ một cờ “done”.

## 33. Thanh toán: idempotency phải đi xuyên nhiều tầng

Xem quy trình tạo đơn học phí:

~~~text
Client -> Order Service -> Payment Provider -> Database -> Email
~~~

### 33.1. Một ý định thanh toán có ID ổn định

Tạo **payment_intent_id** hoặc order ID ổn định ở nơi có thẩm quyền. Trong toàn bộ quá trình thử lại gọi provider, sử dụng **cùng provider idempotency key** theo hợp đồng của provider.

### 33.2. Không đổi provider key mỗi lần timeout

Nếu lần đầu provider đã trừ tiền nhưng response mất, key mới có thể tạo thêm một khoản trừ tiền. Sử dụng cùng key cho cùng ý định, trong window/hợp đồng mà provider bảo đảm.

### 33.3. Kiểm tra trạng thái provider

Khi kết quả không rõ, đọc trạng thái transaction/payment intent theo ID ổn định. Không tự giả định timeout = failed và khởi tạo thanh toán khác.

### 33.4. Webhook có thể bị gửi lặp

Payment provider có thể gửi nhiều webhook cùng event. Xử lý event theo **event_id + transaction** và business state transition hợp lệ. Đừng trừ tiền/cấp quyền lần hai chỉ vì webhook được gửi lại.

### 33.5. Email sau thanh toán

Email thông báo có thể gửi qua outbox với dedup ở mức notification ID. Ngay cả khi email bị lặp vì provider lỗi, trạng thái thanh toán authoritative vẫn không được đổi thêm.

## 34. Hủy công việc sau timeout không đảo ngược side effects

Một HTTP client đóng kết nối có thể khiến server nhận cancellation signal, nhưng:

- DB transaction đã commit không tự đảo ngược.
- Message đã được broker nhận không biến mất.
- Email đã gửi không thể “thu hồi” bằng một exception Python.
- Payment provider có thể tiếp tục xử lý.

### 34.1. Cancellation hợp tác

Một coroutine có thể bắt được cancellation ở điểm await; một worker đang chạy code CPU hoặc network call không hỗ trợ hủy có thể vẫn hoạt động.

### 34.2. Dừng nhận khác hoàn tác

Có thể thiết kế **cancel requested** để worker ngừng làm các bước chưa bắt đầu. Nhưng những bước đã hoàn tất cần **bù trừ (compensation)** nếu nghiệp vụ yêu cầu.

### 34.3. Compensation không phải rollback nguyên tử

Hoàn tiền sau thanh toán thành công là một **nghiệp vụ mới** với trạng thái, lỗi, thời gian và lịch sử riêng. Nó không giống việc transaction chưa bao giờ xảy ra.

### 34.4. Báo trạng thái rõ ràng

Các trạng thái như **PENDING, SUCCEEDED, FAILED, CANCELLATION_REQUESTED, CANCELLED** giúp client biết kết quả thay vì chỉ có boolean success/error.

## 35. Saga và workflow nhiều bước

Một quy trình trải qua nhiều dịch vụ có thể cần một **saga**: chuỗi những local transactions và những hành động bù trừ khi cần.

Ví dụ:

~~~text
1. Tạo order
2. Giữ một chỗ học
3. Thu tiền
4. Xác nhận enrollment
5. Gửi thông báo
~~~

Nếu bước 3 thất bại, có thể cần **giải phóng chỗ giữ**. Nếu bước 4 lỗi sau khi tiền đã được thu, có thể cần retry hoặc bù trừ theo chính sách.

### 35.1. Mỗi bước phải idempotent

Retry bước **reserve seat** không được tăng số chỗ giữ hai lần với cùng reservation ID. Retry bước **charge** không được thu tiền lần hai.

### 35.2. Lưu workflow state bền vững

Một orchestrator hoặc các service tương tác phải biết **bước nào đã hoàn tất** qua dữ liệu bền vững, tránh dựa vào RAM của một tiến trình.

### 35.3. Compensation cũng có thể timeout

Một thao tác hoàn tiền có thể bị timeout giống thanh toán ban đầu, nên cũng cần idempotency, retry và reconciliation.

### 35.4. Không cố biến mọi bước thành một transaction SQL khổng lồ

Nếu có dịch vụ bên ngoài, giao dịch database local không đủ bao phủ tất cả. Saga là một cách **quản lý tính nhất quán qua nhiều local transactions**, không hứa atomicity toàn cục tức thì.

## 36. Lease, worker crash và fencing token

Một hệ thống xử lý job có thể giao việc cho worker A với **lease** hết hạn sau 30 giây. Nếu A bị pause vì GC hoặc máy tạm dừng, lease có thể hết hạn và worker B nhận lại việc.

~~~text
T0: A nhận lease version=10
T1: A bị pause
T2: lease hết hạn
T3: B nhận lease version=11
T4: B xử lý xong
T5: A tiếp tục và cố ghi kết quả cũ
~~~

### 36.1. Lease expiry không làm A biến mất

A có thể tiếp tục thực hiện side effect ngay cả sau khi hệ thống điều phối coi lease của nó đã hết.

### 36.2. Fencing token

Cấp một **version tăng đơn điệu** mỗi lần có owner mới. Nguồn dữ liệu có thẩm quyền chỉ chấp nhận ghi nếu version được phép, từ chối stale worker.

Ví dụ condition:

~~~sql
UPDATE jobs
SET result = $1,
    state = 'completed'
WHERE job_id = $2
  AND lease_version = $3
  AND state = 'running';
~~~

### 36.3. Token cần được hệ thống đích kiểm tra

Chỉ đính kèm version vào message mà storage/payment provider không kiểm tra thì không có tác dụng chặn stale owner.

### 36.4. Số thứ tự không thay idempotency

Một worker có thể ghi lặp cùng event trong version hợp lệ; cần business constraint/dedup cho những side effects không được lặp.

## 37. Dữ liệu cuối cùng có thể nhất quán muộn

Một thao tác ghi thành công vào service A có thể chưa xuất hiện ngay ở search index, cache hoặc read replica.

### 37.1. Retry đọc không làm dữ liệu tức thì đồng bộ

Client GET ngay sau POST có thể thấy 404 ở read replica vì replication lag, dù POST đã commit ở primary.

### 37.2. Polling có deadline

Một client có thể poll trạng thái với backoff hợp lý, dừng khi:

- Tìm thấy trạng thái cuối.
- Deadline hết.
- Nhận lỗi không phục hồi.
- Người dùng hủy.

### 37.3. Read-your-writes

Nếu nghiệp vụ yêu cầu user thấy kết quả vừa ghi, hệ thống cần đường đọc bảo đảm thích hợp: đọc primary, session consistency, version token hoặc chiến lược phù hợp với DB/replication model.

### 37.4. Không gửi lại POST vì GET 404 ở replica

Một GET chưa thấy dữ liệu không tự chứng minh POST chưa xảy ra. Phải kiểm tra **nguồn có thẩm quyền** trước khi tạo một ý định mới.

## 38. Clock skew, timestamp và deadline phân tán

Các máy có đồng hồ wall-clock khác nhau vài ms hoặc hơn tùy môi trường. Vì vậy:

~~~text
Machine A báo 10:00:00.100
Machine B báo 10:00:00.080
~~~

Một message từ A tới B có thể xuất hiện “đến trước khi gửi” nếu chỉ so timestamp wall-clock.

### 38.1. Dùng monotonic để đo thời gian cục bộ

Trong Python, **time.monotonic()** phù hợp để đo khoảng thời gian của một process hơn việc trừ timestamp wall clock.

### 38.2. Khi truyền deadline qua dịch vụ

Nếu dùng absolute timestamp, phải xử lý skew, truyền thông tin offset/remaining budget hoặc tính lại ở hop, và dự phòng phù hợp.

### 38.3. Timestamp không mặc nhiên là thứ tự nhân quả

Để xác định thứ tự cập nhật, có thể cần **version, sequence number, Lamport clock, vector clock hoặc transaction ordering** tùy hệ thống, thay vì chỉ xem thời gian đồng hồ.

### 38.4. Retry budget không dựa trên “đồng hồ server chắc chắn bằng client”

Khi chọn nên retry sau bao lâu, client quản lý ngân sách cục bộ và tôn trọng những gợi ý của server theo hợp đồng; tránh phép so sánh xuyên máy thiếu hiệu chỉnh.

## 39. Python asyncio: retry có deadline và jitter

Ví dụ sau minh họa retry **một thao tác đọc không có side effect nghiệp vụ**. Nó không được áp dụng mù quáng cho POST thanh toán.

Đặc điểm:

- Có **deadline tổng**.
- Có **timeout cho từng attempt**.
- Giới hạn **số attempts**.
- Retry một số **lỗi tạm thời đã chọn**.
- Dùng **full jitter** trước lần thử tiếp theo.
- Không nuốt **CancelledError** của asyncio.
- Dùng **monotonic time** qua event loop.

~~~python
import asyncio
import random

async def retry_read(
    operation,
    *,
    max_attempts=4,
    total_budget=2.0,
    attempt_timeout=0.5,
    base_delay=0.05,
    max_delay=0.4,
):
    if max_attempts < 1:
        raise ValueError("max_attempts phai >= 1")
    if total_budget <= 0 or attempt_timeout <= 0:
        raise ValueError("timeout phai duong")

    loop = asyncio.get_running_loop()
    deadline = loop.time() + total_budget

    for attempt in range(max_attempts):
        remaining = deadline - loop.time()
        if remaining <= 0:
            raise TimeoutError("Da het deadline tong")

        try:
            async with asyncio.timeout(
                min(attempt_timeout, remaining)
            ):
                return await operation()
        except (OSError, TimeoutError):
            if attempt == max_attempts - 1:
                raise

            remaining = deadline - loop.time()
            if remaining <= 0:
                raise TimeoutError("Da het deadline tong")

            cap = min(
                max_delay,
                base_delay * (2 ** attempt),
                remaining,
            )
            await asyncio.sleep(random.uniform(0.0, cap))

    raise AssertionError("Khong the di den day")

async def example():
    state = {"attempts": 0}

    async def read_only_remote_data():
        state["attempts"] += 1
        await asyncio.sleep(0.02)
        if state["attempts"] < 3:
            raise OSError("Loi ket noi tam thoi")
        return {"course_id": 42, "title": "CS"}

    result = await retry_read(read_only_remote_data)
    print(result)
    print("Attempts:", state["attempts"])

asyncio.run(example())
~~~

### 39.1. Kết quả dự kiến

Trong mô phỏng này, khi scheduler và deadline cho phép:

~~~text
{'course_id': 42, 'title': 'CS'}
Attempts: 3
~~~

Các khoảng chờ ngẫu nhiên khác nhau; không dùng kết quả thời gian cụ thể như một bảo đảm.

### 39.2. Vì sao catch (OSError, TimeoutError)?

Chỉ retry **những lỗi được xem là tạm thời trong ví dụ**. Khi dùng HTTP client thật, cần phân loại thêm status và exception theo API thư viện. Không nên retry mọi Exception.

### 39.3. Timeout của asyncio không hủy được mọi effect từ xa

Nếu operation đã gửi lệnh ghi đến server rồi local Task bị timeout, backend có thể vẫn tiếp tục. Do đó ví dụ giới hạn ở **read-only operation**; với write cần idempotency key.

### 39.4. Vì sao không catch CancelledError?

Một request đã bị bên trên hủy cần có thể thoát theo chính sách. Bắt mọi lỗi, nuốt cancellation rồi retry tiếp có thể phá deadline/shutdown.

### 39.5. Đây chưa phải client HTTP production

Chưa có Retry-After, telemetry, circuit breaker, request hedging, per-tenant quota hoặc chính sách tổng retry budget trên nhiều request. Mã chỉ minh họa cơ chế lõi.

## 40. Retry-After và tín hiệu từ downstream

Khi service quá tải, có thể trả HTTP **429** hoặc **503** cùng gợi ý Retry-After:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 2
Content-Type: application/json

{"error":"temporarily_unavailable"}
~~~

Trong ví dụ, **Retry-After: 2** biểu thị một khoảng thời gian theo đơn vị giây của header.

### 40.1. Hai dạng phổ biến

Retry-After có thể là **delta-seconds** hoặc **HTTP date** hợp lệ theo đặc tả. Client phải parse đúng định dạng và xử lý giá trị bất thường.

### 40.2. Retry-After không phải cam kết sẽ thành công

Server đưa gợi ý thời điểm nên thử lại; nó không bảo đảm lúc ấy mọi tài nguyên đã phục hồi.

### 40.3. Kết hợp với deadline

Nếu client còn 500 ms trước deadline nhưng server yêu cầu đợi 2 giây, client không nên âm thầm đợi quá hạn người dùng đã đặt. Có thể kết thúc và hiển thị trạng thái/khả năng thử lại sau bằng hành động riêng.

### 40.4. Tránh tất cả client thử lại cùng một lúc

Có thể kết hợp hướng dẫn Retry-After với jitter/điều phối phù hợp, miễn tôn trọng giới hạn tối thiểu theo hợp đồng ứng dụng.

### 40.5. Response 429 không tự giới hạn traffic

Client không tuân thủ Retry-After vẫn có thể gửi thêm request; hệ thống cần **admission control và rate limiting ở server**, không chỉ gửi header.

## 41. Hedged requests: giảm tail latency và rủi ro nhân tải

**Hedging** là gửi một yêu cầu bổ sung tới bản sao khác nếu lần đầu quá chậm, rồi sử dụng kết quả phù hợp tới trước.

~~~text
T0: Gửi GET tới replica A
T1: Chưa có phản hồi, gửi GET tới replica B
T2: B trả kết quả hợp lệ
T3: Client nhận kết quả B; hủy/không dùng A theo chính sách
~~~

### 41.1. Vì sao có thể giảm p99?

Nếu một bản sao bị chậm bất thường nhưng bản sao khác khỏe, hedging có thể giảm độ trễ đuôi.

### 41.2. Rủi ro

- Tăng số request xử lý ở downstream.
- Khi cả cụm quá tải, hedging có thể khiến quá tải nặng hơn.
- Hai replica có thể trả dữ liệu khác nhau nếu consistency yếu.
- Hủy A không có nghĩa A ngừng xử lý.
- Với lệnh ghi, hedging có thể nhân đôi side effects.

### 41.3. Khi nào mới cân nhắc?

Thường chỉ với **read-only/idempotent requests** có lợi ích rõ và hệ thống đã đo được tail latency; phải có **hedge budget**, giới hạn concurrency và hiểu tính nhất quán dữ liệu.

### 41.4. Hedging không phải fallback miễn phí

Nếu một request có chi phí database lớn, việc nhân đôi truy vấn có thể làm cả hai request chậm hơn. Cần đo hiệu năng toàn hệ thống, không chỉ latency của một client.

## 42. Timeout không đồng nghĩa failure detector hoàn hảo

Một service A chờ service B quá lâu và coi B là “không phản hồi”. Có thể B:

- Đã crash.
- Đang dừng vì GC.
- Đang xử lý rất chậm.
- Bị cô lập mạng tạm thời.
- Đã hoàn tất nhưng response mất.

Từ **sự im lặng**, A không thể luôn xác định chính xác B đã chết hay chỉ đang chậm trong mô hình mạng bất đồng bộ không có giới hạn độ trễ chắc chắn.

### 42.1. Failure suspicion

Timeout thường cung cấp **tín hiệu nghi ngờ lỗi**, không phải chứng minh trạng thái nội bộ của nút từ xa.

### 42.2. Heartbeat cũng có false positives

Heartbeat không đến đúng hạn có thể do mạng chậm hoặc scheduler pause. Các hệ thống membership thường phải chấp nhận một đánh đổi giữa **phát hiện nhanh** và **nghi ngờ nhầm**.

### 42.3. Liên hệ với retry

Do kết quả thực thi không rõ, retry phải dùng idempotency/dedup nếu operation có side effect.

### 42.4. Liên hệ với lease và fencing

Nếu một owner bị coi là lỗi rồi thay bằng owner mới, owner cũ vẫn có thể tiếp tục chạy. **Fencing token** tại nguồn dữ liệu có thẩm quyền bảo vệ trước ghi muộn từ worker cũ.

## 43. Backpressure trước khi retry

Giả sử 500 request/s đổ vào một downstream chỉ xử lý 300 request/s. Nếu server nhận mọi request vào queue và client retry khi đợi quá lâu, tải mới có thể vượt xa 500/s.

### 43.1. Một queue không giới hạn là nguy hiểm

Số backlog có xu hướng tăng nếu tốc độ đến \(\lambda\) lớn hơn tốc độ xử lý \(\mu\) trong thời gian dài:

\[
\Delta Q \approx (\lambda-\mu)\Delta t
\]

trong mô hình đơn giản không có drop và tốc độ ổn định.

Nếu \(\lambda=500/s,\mu=300/s\), backlog có thể tăng khoảng 200 item/s.

### 43.2. Kết hợp backpressure và retry budget

- Bounded queue.
- Concurrency semaphore/pool.
- Giới hạn payload.
- Admission reject trước khi tiêu tốn quá nhiều RAM.
- HTTP 429/503 và chỉ thị phù hợp.
- Backoff/jitter phía client.
- Circuit breaker khi dependency suy giảm.
- Retry budget ở client, proxy và service.

### 43.3. Không giải quyết chỉ bằng tăng timeout

Timeout dài hơn có thể khiến nhiều request tiếp tục chờ trong RAM, trong khi throughput downstream vẫn thấp hơn input.

### 43.4. Năng lực là giới hạn vật lý

Không có thuật toán scheduling nào cho phép nhận vô hạn công việc trong RAM hữu hạn khi tốc độ đến lớn hơn tốc độ xử lý vô thời hạn. Cần điều tiết, mở rộng năng lực hoặc chính sách lưu bền vững/từ chối.

## 44. Tính nhất quán khi retry qua nhiều bản sao

Một hệ thống có replica để tăng khả dụng. Tuy nhiên:

~~~text
Client -> replica A: ghi v10
Client -> replica B: đọc ngay -> có thể thấy v9
~~~

### 44.1. Đọc và ghi cần hợp đồng consistency

Một số lựa chọn:

- Đọc từ primary sau khi ghi.
- Read-your-writes qua session/version token.
- Quorum read/write phù hợp với thuật toán replication.
- Chấp nhận eventual consistency với polling/backoff.

### 44.2. Retry GET qua replica khác

GET có thể idempotent nhưng hai replica trả **representation khác nhau theo thời điểm và độ trễ replication**. Idempotent không có nghĩa response phải giống nhau.

### 44.3. Retry của write phải đến nơi có thẩm quyền

Nếu nhiều node đều nhận ghi độc lập, idempotency record và unique constraint cần được phối hợp theo mô hình consistency phù hợp. Một key chỉ lưu ở cache local của replica A có thể không giúp replica B phát hiện duplicate.

### 44.4. Reconciliation

Khi dữ liệu có thể tạm khác nhau, thiết kế cần quy tắc **so sánh phiên bản, hòa giải, phát hiện trùng và xử lý conflict** theo nghiệp vụ.

## 45. Độ an toàn và độ sống: hai mục tiêu khác nhau

Trong thiết kế phân tán:

- **Safety:** không có điều gì sai xảy ra, ví dụ không thu tiền hai lần cho cùng payment intent.
- **Liveness:** công việc hợp lệ cuối cùng có thể tiến triển hoặc kết thúc theo những giả định hoạt động phù hợp.

### 45.1. At-most-once dễ đánh đổi liveness

Nếu chỉ đánh dấu “đã thấy key” và không cho retry, ta có thể tránh lặp nhưng bỏ mất việc khi server crash trước side effect.

### 45.2. At-least-once dễ đánh đổi safety nếu thiếu dedup

Retry tới khi hoàn tất giúp giảm khả năng mất việc trong những giả định ổn định, nhưng có thể áp dụng nhiều lần một side effect.

### 45.3. Kết hợp để đạt mục tiêu

- Retry có hạn để tăng cơ hội hoàn tất.
- Idempotency để tránh lặp effect.
- Durable state để phục hồi sau crash.
- Timeout/deadline để không chờ vô hạn.
- Reconciliation để giải quyết kết quả không rõ.

### 45.4. Không hứa tiến triển trong mọi điều kiện

Nếu mạng bị chia cắt vô hạn hoặc toàn bộ storage hỏng, không thể cam kết mọi operation sẽ hoàn tất. Thiết kế phải công bố **giả định lỗi và mức bảo đảm**.

## 46. Observability: đo retry và những kết quả không rõ

Một hệ thống cần theo dõi không chỉ số request thành công mà còn **hành trình của một operation qua nhiều attempts**.

| Chỉ số | Ý nghĩa | Rủi ro nếu bất thường |
| --- | --- | --- |
| **Initial request rate** | Tốc độ ý định mới | Quá tải từ nguồn |
| **Retry request rate** | Số lần gửi lại | Retry storm |
| **Attempts per operation** | Mức khuếch đại | Quá nhiều tầng retry |
| **Timeout rate** | Tỷ lệ vượt deadline | Backend chậm/mạng lỗi |
| **Retry success rate** | Phần retry đem lại thành công | Retry vô ích nếu thấp |
| **Idempotency dedup hit** | Tỷ lệ request trùng được nhận ra | Client gửi lại nhiều |
| **Key/payload conflicts** | Dùng lại key với dữ liệu khác | Bug client hoặc hành vi bất thường |
| **IN_PROGRESS age** | Thời gian record đang xử lý | Stuck worker/lease lỗi |
| **Inbox duplicate rate** | Message được giao lại | ACK/broker/worker failure |
| **Outbox backlog age** | Độ trễ phát event | Broker lỗi hoặc worker thiếu |
| **p50/p95/p99 latency** | Độ trễ của attempt và operation | Tail latency |
| **Downstream saturation** | Connection/worker queue | Quá tải đang hình thành |
| **Compensation failure** | Bù trừ thất bại | Workflow chưa hội tụ |

### 46.1. Operation ID khác attempt ID

Một ý định có **operation_id cố định**, còn mỗi lần thử có **attempt_id khác nhau**. Cách này giúp log/tracing phân biệt một giao dịch được retry ba lần với ba giao dịch độc lập.

### 46.2. Tracing qua nhiều service

Có thể truyền trace context để quan sát chuỗi request, trong khi **idempotency key** giữ vai trò nghiệp vụ riêng. Không đồng nhất trace ID với idempotency key nếu scope/lifecycle không khớp.

### 46.3. Không log thông tin nhạy cảm

Idempotency key không tự là credential nhưng có thể liên quan giao dịch; token, số thẻ, payload thanh toán và dữ liệu cá nhân phải được che hoặc loại khỏi log theo chính sách.

### 46.4. Theo dõi trạng thái không rõ

Một operation ở trạng thái **UNKNOWN/RECONCILIATION_REQUIRED** cần có metric và quy trình vận hành, không chỉ ghi log rồi hy vọng tự hết.

## 47. Fault injection: kiểm tra những thời điểm khó nhất

Những lỗi nguy hiểm nhất thường nằm ở **ranh giới commit và acknowledgment**.

### 47.1. Ma trận lỗi

| Thời điểm injected failure | Điều cần xác minh |
| --- | --- |
| Trước khi request đến server | Retry hợp lệ sẽ tạo một effect |
| Sau khi server nhận, trước transaction | Retry không làm sai trạng thái |
| Giữa transaction chưa commit | Recovery/rollback đúng |
| Sau commit, trước HTTP response | Retry trả kết quả cũ, không tạo effect mới |
| Sau DB commit, trước publish event | Outbox cho phép tiếp tục |
| Sau publish event, trước mark sent | Consumer dedup khi event trùng |
| Sau consumer commit, trước ACK broker | Inbox ngăn áp dụng effect hai lần |
| Giữa lúc lease hết và owner cũ hồi phục | Fencing ngăn stale writes |
| Khi key hết retention nhưng request cũ còn tới | Chính sách expiry rõ và bảo vệ nghiệp vụ |
| Khi downstream quá tải | Retry budget/backpressure không làm OOM |

### 47.2. Test cần kiểm tra bất biến

Không chỉ kiểm tra “client nhận 201” mà phải kiểm tra:

~~~text
Số order được tạo cho cùng key = 1
Số lần giữ chỗ active đúng business invariant
Số khoản charge thành công cho cùng payment intent = 1
Outbox/inbox state nhất quán với business effect
Không có stale worker ghi đè result version mới
~~~

### 47.3. Một lần test thành công chưa đủ

Lịch thực thi, timing, replication lag và mạng có nhiều trường hợp. Kết hợp test có định hướng, stress, concurrency test, fault injection và thiết kế giao dịch được chứng minh.

### 47.4. Không inject failure trên dữ liệu thật tùy tiện

Các thử nghiệm crash/network partition hoặc lỗi commit có thể gây side effects. Dùng staging, sandbox provider, dữ liệu giả và cơ chế cách ly thích hợp.

## 48. Phân biệt lỗi client thấy với trạng thái nghiệp vụ

Một hệ thống có thể có hai lớp trạng thái:

**Trạng thái liên lạc:**

~~~text
RESPONSE_RECEIVED
TIMEOUT
CONNECTION_FAILED
CANCELLED_LOCALLY
~~~

**Trạng thái operation:**

~~~text
NOT_FOUND
ACCEPTED
RUNNING
SUCCEEDED
FAILED_FINAL
NEEDS_RECONCILIATION
~~~

### 48.1. Tại sao không dùng một boolean success?

Client timeout nhưng operation đã SUCCEEDED là tình huống có thật. Nếu lưu **success=false** chỉ vì timeout, dữ liệu hiển thị có thể sai.

### 48.2. Endpoint tra cứu trạng thái

Ví dụ:

~~~http
GET /api/operations/op-123 HTTP/1.1
Authorization: Bearer <token>
Accept: application/json

~~~

Response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{"operationId":"op-123","state":"SUCCEEDED","resourceId":"order-981"}
~~~

### 48.3. Kiểm tra quyền

Không cho user A tra trạng thái hoặc nhận response của user B chỉ vì biết operation ID.

### 48.4. Khi operation không tồn tại

**404** có thể nghĩa request chưa được ghi nhận hoặc chỉ đơn giản không thuộc phạm vi user, tùy API. Nó không tự là bằng chứng rằng **mọi side effect ở provider bên ngoài chưa xảy ra**.

## 49. Thiết kế retry theo loại thao tác

| Thao tác | Cách xử lý khi timeout | Cơ chế bảo vệ chủ yếu |
| --- | --- | --- |
| GET danh sách khóa học | Retry có hạn khi lỗi tạm thời | Safe/idempotent, cache, deadline |
| GET hồ sơ riêng | Retry có hạn; luôn xác thực | Authorization, deadline |
| PUT đặt cấu hình | Có thể retry cùng payload | Idempotent semantics + If-Match khi có concurrency |
| DELETE một session | Có thể retry theo hợp đồng | Resource identity, auth, response semantics |
| POST tạo order | Không tự tạo ý định khác | Idempotency key + durable result |
| POST charge payment | Xác minh khi không rõ | Payment intent/provider key/reconciliation |
| PATCH tăng điểm +10 | Không retry mù | Operation ID + atomic dedup/transaction |
| Worker gửi email | Retry theo notification ID | Outbox, dedup nếu provider hỗ trợ |
| Worker xử lý message | ACK sau durable effect | Inbox dedup + transaction |
| Cập nhật số chỗ còn lại | Dùng conditional update/constraint | Atomicity tại authoritative DB |
| Tác vụ tính toán không side effect | Retry với checkpoint nếu hợp lý | Bounded queue, version, resource budget |

### 49.1. Cần định nghĩa phạm vi lũy đẳng

Ví dụ POST /calculate-sum không ghi gì ở DB có thể lặp an toàn về kết quả toán học, nhưng vẫn tốn CPU. POST không tự đảm bảo idempotent về ngữ nghĩa HTTP; **API cụ thể** có thể thiết kế được.

### 49.2. Không đánh đồng idempotency với consistency

Lặp cùng order key một lần hay nhiều lần có thể cho một order, nhưng người dùng khác vẫn có thể tranh chấp chỗ học. Cần business constraints và concurrency control.

### 49.3. Kết hợp mô hình tải

Retry đúng về dữ liệu mà không giới hạn số lần có thể làm sập hệ thống. Tính đúng và khả năng hoạt động phải được thiết kế chung.

## 50. Case study: ghi danh khóa học trong hệ thống nhiều service

Một hệ thống học tập có các thành phần:

~~~mermaid
flowchart TD
    WEB["Web/mobile client"] --> API["Enrollment API"]
    API --> DB["Enrollment DB"]
    DB --> OUTBOX["Outbox table"]
    OUTBOX --> BROKER["Message broker"]
    BROKER --> PAYMENT["Payment worker"]
    BROKER --> NOTIFY["Notification worker"]
    PAYMENT --> PROVIDER["Payment provider"]
    NOTIFY --> EMAIL["Email service"]
    API --> STATUS["GET operation status"]
~~~

### 50.1. Người học gửi yêu cầu

Client tạo một **client_request_id** ổn định và gọi POST /enrollments với user identity, courseId, idempotency key.

### 50.2. API xác thực và ghi ý định

Trong một DB transaction:

1. Xác thực/ủy quyền người học.
2. Kiểm tra payload và thông tin khóa học có thẩm quyền.
3. Nhận diện key nếu request đã được xử lý.
4. Áp dụng ràng buộc số chỗ/không trùng nếu nghiệp vụ yêu cầu.
5. Tạo enrollment ở trạng thái PENDING/RESERVED.
6. Ghi outbox event có ID ổn định.
7. Lưu kết quả idempotency và COMMIT.

### 50.3. API trả gì?

Nếu enrollment đã được tạo đủ điều kiện, có thể trả **201 Created**. Nếu một workflow thanh toán/chấm chưa hoàn tất, có thể trả **202 Accepted** với operation ID và endpoint theo dõi. Lựa chọn phụ thuộc **hợp đồng nghiệp vụ**, không phải cứ async thì phải trả 202.

### 50.4. Khi client timeout sau commit

Retry với **cùng key** nhận lại resource/operation đã lưu. Không tạo enrollment thứ hai.

### 50.5. Payment worker xử lý event

Worker nhận event, dùng provider idempotency key gắn với enrollment/payment intent; kết quả xử lý có thể được ghi vào DB transaction và phát tiếp event qua outbox.

### 50.6. Khi broker giao lại event

Inbox dedup giúp worker không áp dụng lại local business effect; provider key giúp chống nhân đôi charge trong phạm vi provider hỗ trợ.

### 50.7. Khi trạng thái chưa rõ

API hiển thị **PENDING/VERIFYING**, worker/reconciliation job truy vấn payment provider theo ID ổn định. Không tự tạo yêu cầu thanh toán mới.

### 50.8. Khi gửi thông báo thất bại

Outbox notification cho phép retry độc lập, nhưng người học đã được ghi danh/thanh toán không bị hủy chỉ vì email chưa đến, trừ khi nghiệp vụ định nghĩa khác.

### 50.9. Ràng buộc tải

- Bounded ingress/queue.
- Pool kết nối DB có giới hạn.
- Max attempts và retry budget.
- Backoff/jitter cho provider.
- Kiểm soát số payment calls in-flight.
- Metrics tuổi PENDING, outbox backlog và reconciliation errors.

### 50.10. Kết luận của case study

Chống duplicate không phải chỉ một header ở API. Đó là **định danh xuyên suốt và trạng thái bền vững** ở từng ranh giới có thể retry.

## 51. Những nhầm lẫn phổ biến

| Hiểu nhầm | Vấn đề | Cách hiểu đúng |
| --- | --- | --- |
| “Timeout nghĩa server chưa làm” | Response có thể mất sau commit | Trạng thái operation chưa rõ |
| “Retry luôn tăng độ tin cậy” | Có thể tăng tải và nhân effect | Phân loại lỗi + budget + idempotency |
| “Sleep 1 giây rồi retry là đủ” | Herd và deadline | Backoff + jitter + caps |
| “Một timeout=1 bảo đảm toàn call xong trong 1 giây” | Thư viện có nhiều loại timeout | Đọc contract, dùng deadline tổng |
| “Retry mọi HTTP 500” | Side effect có thể đã commit | Xem operation semantics |
| “POST không bao giờ retry được” | Có thể có idempotency key | Thiết kế và công bố hợp đồng |
| “PUT lũy đẳng nên không mất cập nhật” | Hai payload khác nhau có thể tranh chấp | If-Match/version |
| “Lũy đẳng nghĩa response giống từng byte” | Effect mới là phạm vi chính | Response theo contract |
| “Idempotency key là bí mật xác thực” | Key có thể bị đoán/rò | Auth + scope + authorization |
| “Đổi key mỗi attempt an toàn hơn” | Tạo ý định mới | Giữ key cho cùng operation |
| “Chỉ kiểm tra key trước insert là đủ” | TOCTOU race | Unique constraint + transaction |
| “Unique dedup row bảo vệ mọi API ngoài DB” | External side effects nằm ngoài transaction | Outbox/provider idempotency |
| “Đã ACK broker tức DB commit” | Hai transaction khác nhau | ACK sau durable effect |
| “At-least-once nghĩa đúng một lần” | Message có thể được gửi lại | Inbox/dedup |
| “Outbox không bao giờ phát duplicate” | Crash sau publish trước mark-sent | Consumer phải idempotent |
| “Exactly-once framework bao luôn email” | External effect ngoài scope | Xem phạm vi guarantee |
| “Lease hết là worker cũ dừng” | Worker có thể bị pause | Fencing token ở target |
| “Hai request idempotent khác nhau không xung đột” | Idempotency theo cùng request | OCC/transaction/ordering |
| “GET 404 ở replica nghĩa POST chưa commit” | Replication lag | Kiểm tra authoritative state |
| “Truyền absolute deadline qua máy luôn chính xác” | Clock skew | Remaining budget/điều chỉnh |
| “Chỉ tăng timeout là sửa quá tải” | Backlog và in-flight tăng | Backpressure/admission |
| “Thử nghiệm happy path đủ cho payment” | Lỗi xuất hiện ở commit/ack boundary | Fault injection + reconciliation |
| “Có một ID nghĩa mọi service tự dedup” | Cần implementation tại từng tầng | Duy trì identity và kiểm tra |
| “Giao dịch thành công = email đã gửi” | Khác ranh giới | Outbox/retry và observability |

## 52. Bài tập vận dụng

### Bài 1 — Timeout không rõ kết quả

Client gửi POST tạo đơn hàng và hết thời gian chờ sau hai giây. Hãy nêu ba trạng thái có thể có ở server mà client không phân biệt được chỉ từ timeout.

### Bài 2 — Loại timeout

Phân biệt **connect timeout**, **read timeout** và **end-to-end deadline**. Vì sao đặt 1 giây cho một socket read không luôn bảo đảm toàn bộ request kết thúc trong một giây?

### Bài 3 — Deadline tổng

Một request có deadline 1,5 giây, lần đầu đã mất 600 ms và chờ backoff 200 ms. Không tính overhead, còn bao nhiêu ngân sách cho lần tiếp theo?

### Bài 4 — Exponential backoff

Với \(d_0=100\) ms, trần 800 ms, hãy cho biết dãy trần backoff của năm lần chờ đầu.

### Bài 5 — Jitter

Tại sao 1000 client cùng chờ đúng 1 giây có thể nguy hiểm? Full jitter thay đổi điều gì?

### Bài 6 — Retry amplification

Gateway retry tối đa ba attempts, service A retry tối đa hai attempts, service B retry tối đa bốn attempts. Trong tình huống xấu giả định các tầng đều retry độc lập, một request gốc có thể dẫn tới bao nhiêu lần gọi tầng sâu nhất?

### Bài 7 — Toán học của lũy đẳng

Chứng minh bằng ví dụ **set(flag,true)** lũy đẳng và **increment(counter)** không lũy đẳng.

### Bài 8 — Safe và idempotent

GET, PUT và POST khác nhau thế nào về safe/idempotent theo HTTP? Vì sao response của hai lần DELETE có thể khác nhau mà operation vẫn idempotent?

### Bài 9 — Dùng lại key sai payload

Client gửi key K với courseId 42 rồi gửi lại key K với courseId 99. Server nên làm gì? Vì sao cần fingerprint?

### Bài 10 — Race khi check-then-insert

Hai request cùng key K đồng thời đọc rằng chưa có record, sau đó đều tạo order. Vì sao chỉ “SELECT trước rồi INSERT” không ngăn duplicate?

### Bài 11 — Transaction và crash

Một transaction ghi order và idempotency result cùng nhau. Server crash ngay sau COMMIT, trước khi trả response. Retry cùng key nên có hành vi gì?

### Bài 12 — Retention

Server xóa idempotency key sau một giờ nhưng client còn retry sau ba giờ. Rủi ro gì và có những biện pháp nào?

### Bài 13 — Inbox dedup

Consumer đã COMMIT thay đổi DB nhưng crash trước ACK broker. Khi broker phát lại, làm sao tránh áp dụng lại effect?

### Bài 14 — Outbox

Tại sao ghi event vào outbox cùng transaction order tốt hơn commit order rồi publish trực tiếp? Outbox có tự bảo đảm không bao giờ publish trùng không?

### Bài 15 — Exactly-once

Một streaming framework bảo đảm exactly-once trong internal state nhưng handler gọi email API. Có thể khẳng định email được gửi đúng một lần không?

### Bài 16 — Lease và stale worker

Worker A giữ lease v10 bị pause, worker B nhận v11 và ghi xong, A quay lại ghi kết quả. Cơ chế gì ngăn A phá kết quả của B?

### Bài 17 — Replica lag

Client POST thành công trên primary rồi GET ngay ở read replica thấy 404. Có nên POST một lần mới với key khác không? Giải thích.

### Bài 18 — Retry storm

Một dependency xử lý 300 requests/s nhưng nhận 500 requests/s. Client timeout rồi retry ngay. Nêu ba cơ chế hạn chế vòng lặp quá tải.

### Bài 19 — Payment timeout

Payment provider có thể đã trừ tiền dù client chưa nhận response. Cần định danh và các bước xác minh nào trước khi retry?

### Bài 20 — Thiết kế end-to-end

Nền tảng học tập nhận yêu cầu ghi danh, thanh toán qua provider và gửi email. Hãy đề xuất cơ chế timeout/retry, idempotency, transaction, outbox/inbox, trạng thái cho người dùng và ít nhất bốn chỉ số giám sát.

## 53. Gợi ý lời giải

**Bài 1.** Request có thể chưa tới server; server có thể đang xử lý; server có thể đã COMMIT nhưng response mất. Timeout không phân biệt ba trạng thái này.

**Bài 2.** Connect timeout giới hạn thiết lập kết nối, read timeout giới hạn chờ nhận dữ liệu theo API, deadline tổng giới hạn toàn quy trình gồm các stages/retry. Một số thư viện dùng per-read timeout thay vì tổng thời gian từ đầu đến cuối.

**Bài 3.** \(1500-600-200=700\) ms còn lại, trước overhead và thời gian dự phòng. Attempt timeout tiếp theo không nên lớn hơn ngân sách còn.

**Bài 4.** Các trần chờ: **100, 200, 400, 800, 800 ms** theo \(d_k=\min(800,100\cdot2^k)\).

**Bài 5.** Các client gửi lại đồng thời tạo **thundering herd**, khiến backend chịu burst mới. Full jitter phân tán khoảng chờ ngẫu nhiên trong \([0,c_k]\), giảm đồng bộ hóa thời điểm retry.

**Bài 6.** Có thể tới \(3\times2\times4=\mathbf{24}\) attempts ở tầng sâu nhất trong mô hình xấu giả định.

**Bài 7.** Đặt true hai lần cho kết quả true giống một lần. Tăng \(x\mapsto x+1\) hai lần thành \(x+2\), khác một lần \(x+1\).

**Bài 8.** GET safe và idempotent; PUT không safe nhưng idempotent theo method semantics; POST không bảo đảm idempotent chung. DELETE lần đầu trả 204, lần sau 404 vẫn có thể giữ hiệu ứng “không còn tài nguyên” sau các lần.

**Bài 9.** Trả lỗi xung đột theo hợp đồng, không tạo enrollment mới. Fingerprint ràng key với payload/operation được chuẩn hóa để phát hiện tái sử dụng sai.

**Bài 10.** Có khoảng TOCTOU: cả hai cùng thấy key chưa tồn tại trước khi bên nào ghi. Cần unique constraint và transaction/nghiệp vụ cùng phạm vi atomic.

**Bài 11.** Khi order và result đã COMMIT, retry cùng key phải đọc lại result, ví dụ trả resource ID cũ, **không tạo order thứ hai**.

**Bài 12.** Key bị xóa sớm làm retry cũ bị coi là operation mới và có thể duplicate. Chọn retention phù hợp, giới hạn client retry, dùng business unique key hoặc authoritative operation ID để xác minh lâu dài.

**Bài 13.** Dùng processed_events/inbox với unique event_id và áp dụng business effect trong **cùng DB transaction**. Khi redelivery, key đã tồn tại nên không thực hiện lại local effect, sau đó ACK theo chính sách.

**Bài 14.** Ghi outbox cùng transaction bảo đảm khi order đã COMMIT thì event cần phát tồn tại để worker tiếp tục. Outbox có thể publish trùng nếu crash sau publish trước mark-sent, do đó consumer vẫn cần idempotency.

**Bài 15.** Không. Bảo đảm exactly-once chỉ trong phạm vi state/broker/transaction được framework hỗ trợ; external email API có side effect riêng. Cần notification ID/idempotency ở provider hoặc giải pháp reconciliation.

**Bài 16.** Dùng **fencing token/lease_version tăng**, nơi ghi có thẩm quyền chỉ nhận update khi version trùng owner hiện tại và state hợp lệ. Lease expiry một mình không dừng A.

**Bài 17.** Không. Read replica có thể chưa nhận bản ghi do replication lag. Nên truy vấn primary/authoritative operation status hoặc dùng read-your-writes; không tạo ý định mới chỉ vì replica chưa thấy.

**Bài 18.** Bounded queue/admission control; backoff với jitter và retry budget; circuit breaker hoặc rate limiting/concurrency cap. Cần tăng capacity/giảm tải nếu chênh lệch 500>300 kéo dài.

**Bài 19.** Dùng payment intent/order ID ổn định và **cùng provider idempotency key** theo hợp đồng; query trạng thái provider, đối chiếu local DB/webhook rồi mới quyết định retry. Không dùng key mới cho cùng ý định.

**Bài 20.** Client tạo idempotency key cho một lần ghi danh, gọi API với deadline tổng và retry có hạn. API dùng transaction/unique constraint để ghi enrollment, idempotency result và outbox. Payment worker dùng inbox dedup/provider payment key, xử lý kết quả qua DB transaction/outbox; notification worker dùng notification ID và retry có kiểm soát. Client thấy PENDING/VERIFYING/SUCCEEDED/FAILED hoặc đọc operation status sau timeout. Theo dõi timeout rate, attempts per operation, idempotency dedup hits, inbox duplicates, outbox age, payment reconciliation failures, p95/p99 latency và saturation.

## 54. Checklist thực hành

### Hiểu failure model

- [ ] Có phân biệt kết quả client quan sát với trạng thái server đã thực hiện?
- [ ] Có trường hợp server commit thành công nhưng response thất lạc?
- [ ] Có phân biệt timeout với việc hủy hoặc rollback?
- [ ] Có biết request có thể đi qua proxy, service, DB và broker?
- [ ] Có mô hình hóa worker crash trước/sau ACK?

### Deadline và retry

- [ ] Có deadline tổng, không chỉ timeout từng network read?
- [ ] Mỗi attempt có timeout và cap theo ngân sách còn lại?
- [ ] Có danh sách lỗi được retry, lỗi không retry?
- [ ] Có max attempts và retry budget?
- [ ] Có backoff + jitter?
- [ ] Có tôn trọng Retry-After khi phù hợp?
- [ ] Có tránh nhiều tầng tự retry không phối hợp?
- [ ] Có giới hạn số request retry in-flight?
- [ ] Có tránh nuốt cancellation và retry sau khi request bị hủy?

### Idempotency

- [ ] Một ý định nghiệp vụ dùng một key ổn định?
- [ ] Ý định mới có key mới?
- [ ] Key có scope tenant/user/operation phù hợp?
- [ ] Payload được validate và fingerprint theo hợp đồng?
- [ ] Có lỗi rõ khi key trùng nhưng payload khác?
- [ ] Có unique constraint và transaction chống race?
- [ ] Có lưu result/resource ID đủ bền vững để trả cho retry?
- [ ] Có chiến lược xử lý concurrent requests cùng key?
- [ ] Có retention/expiry hợp lý?
- [ ] Có authorization cả khi replay response?
- [ ] Có business constraints bổ sung dedup?

### Message broker và workflow

- [ ] ACK message sau durable effect theo giao thức?
- [ ] Inbox dedup và local effect có cùng transaction khi có thể?
- [ ] Outbox record nằm cùng transaction với thay đổi nghiệp vụ?
- [ ] Consumer xử lý được event trùng và event đến muộn?
- [ ] Có kiểm soát worker lease và stale writes/fencing?
- [ ] External API có idempotency key riêng hoặc đường reconciliation?
- [ ] Có quy trình compensation nếu cần?
- [ ] Có phân biệt at-least-once delivery với exactly-once effects?

### Vận hành và kiểm thử

- [ ] Có admission control/queue limit khi downstream suy giảm?
- [ ] Có circuit breaker/bulkhead nếu phù hợp?
- [ ] Có metrics timeout, retry, dedup, reconciliation và backlog age?
- [ ] Có operation ID và attempt ID để trace?
- [ ] Có test crash sau commit trước response?
- [ ] Có test publish trước ACK/mark sent?
- [ ] Có test hai request cùng key tới đồng thời?
- [ ] Có test key trùng nhưng payload khác?
- [ ] Có test worker lease hết rồi quay lại?
- [ ] Có test replication lag và retry storm?
- [ ] Có kế hoạch khôi phục những operation kết quả không rõ?

## 55. Tổng kết

**Timeout** không có nghĩa server chưa xử lý request; nó chỉ nói rằng phía chờ chưa nhận được kết quả trong ngân sách thời gian đã định. **Retry** giúp vượt qua một số lỗi tạm thời nhưng có thể nhân tải, tăng latency và lặp những tác dụng phụ. **Lũy đẳng** giúp cùng một ý định được gửi lại mà không làm thay đổi hiệu ứng nghiệp vụ theo cách không mong muốn.

Một chính sách retry an toàn cần **deadline tổng, giới hạn attempts, phân loại lỗi, exponential backoff, jitter và retry budget**. Một API ghi dữ liệu cần **idempotency key có scope/payload hợp lệ, trạng thái bền vững, unique constraint và transaction**; nếu side effects nằm ngoài cùng database, cần thêm **outbox/inbox, provider idempotency, workflow và reconciliation**.

Các ngữ nghĩa **at-most-once**, **at-least-once** và **effectively-once** phải được hiểu theo phạm vi cụ thể. Một broker có thể giao lại message; một worker có thể crash trước ACK; một thanh toán có thể thành công dù response thất lạc; và một lease hết hạn không làm worker cũ ngừng chạy. Tính đúng đòi hỏi kết hợp **operation identity, transaction, version/fencing, đồng bộ trạng thái và kiểm thử lỗi tại các ranh giới khó quan sát**.

Trong các ứng dụng cần tính bền vững, hệ điều hành, mạng và database cùng tham gia đường xử lý. Nhưng mỗi tầng có hợp đồng riêng: một HTTP timeout không rollback transaction, một DB commit không bảo đảm email đã gửi, và một idempotency key không tự thực thi dedup nếu server không thiết kế cơ chế lưu trạng thái tương ứng.

Câu hỏi cần luôn đặt là: **“Nếu request được thực hiện nhưng câu trả lời bị mất, ai sẽ biết trạng thái thật, lần thử lại được nhận diện như thế nào, hiệu ứng nào có thể bị lặp, và hệ thống phục hồi bằng cơ chế nào mà không tạo thêm tác dụng phụ?”** Trả lời rõ những câu hỏi đó là nền tảng để xây dựng hệ thống phân tán tin cậy khi mạng chậm, server lỗi và công việc bị gửi lại.

