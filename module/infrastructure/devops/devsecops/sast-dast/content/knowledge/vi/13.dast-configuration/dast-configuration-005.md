# Điều chỉnh timeout, retry, mức đồng thời và tốc độ gửi

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **timeout**, **retry**, **concurrency** (số yêu cầu đồng thời) và **rate limit** (tốc độ gửi yêu cầu) khi cấu hình DAST.
- Lựa chọn ngưỡng thời gian chờ theo độ trễ đo được, đặc tính endpoint, phạm vi mạng và giới hạn của môi trường kiểm thử.
- Xác định khi nào được phép retry; áp dụng **exponential backoff**, jitter, giới hạn lần thử và xử lý **Retry-After** mà không vô tình thực hiện lại thao tác có tác dụng phụ.
- Điều tiết lưu lượng theo host, endpoint, vai trò, tài khoản và môi trường, phân biệt giới hạn tốc độ với số request đang chờ phản hồi.
- Cấu hình, theo dõi và tinh chỉnh lượt kiểm tra **OWASP ZAP** ở mức khái niệm; đọc đúng phản hồi 429, 408, 502/503/504 và tình trạng mất phiên.
- Đưa các tham số vận hành vào quy trình **CI/CD** cùng bằng chứng độ bao phủ, lý do điều chỉnh và tiêu chí dừng an toàn.

## 1. Vì sao cấu hình tốc độ và thời gian chờ là vấn đề bảo mật?

Trong module **DEVSECOPS_SAST_DAST**, DAST (Dynamic Application Security Testing) kiểm tra ứng dụng **đang chạy** bằng HTTP(S), khác với SAST (Static Application Security Testing) như Semgrep và CodeQL phân tích mã hoặc luồng dữ liệu. DAST chỉ có thể nhận xét những hành vi được thực sự quan sát trong **môi trường, vai trò và điều kiện tải cụ thể**.

Một công cụ có thể phát sinh hàng nghìn request khi duyệt ứng dụng, nhập đặc tả OpenAPI và chạy các phép kiểm thử. Nếu cấu hình quá nhanh, nó có thể:

- Làm nghẽn service, connection pool, cơ sở dữ liệu, queue hoặc hạ tầng staging.
- Kích hoạt bảo vệ **429 Too Many Requests**, WAF hoặc cơ chế khóa tài khoản.
- Khiến token hết hạn, request bị xếp hàng lâu hoặc quá trình scan dùng sai session.
- Tạo kết quả nhiễu: 502/503/504 do quá tải được diễn giải nhầm thành lỗi ứng dụng trong điều kiện bình thường.
- Bỏ sót route vì timeout trước khi nhận response hoặc vì scanner chấm dứt một pha quá sớm.

Ngược lại, timeout quá dài cùng quá nhiều lượt retry có thể kéo job kéo dài không kiểm soát, làm tăng tải và khiến kết quả CI đến muộn hoặc không thể hoàn tất.

**Mục tiêu đúng không phải là gửi được nhiều request nhất.** Mục tiêu là thu được **bằng chứng kiểm thử tin cậy** trên phạm vi được phép với mức tác động đã thống nhất, đồng thời biết chính xác những ca nào bị timeout, throttling, mất phiên hoặc chưa hoàn thành.

### 1.1. Bốn nút điều chỉnh, bốn câu hỏi khác nhau

| Tham số | Câu hỏi nó giải quyết | Ví dụ | Điều nó **không** tự giải quyết |
|---|---|---|---|
| Timeout | Chờ bao lâu trước khi xem một bước/response không hoàn tất? | Chờ response tối đa 15 giây | Không giới hạn số request đang chạy |
| Retry | Có gửi lại một thao tác lỗi, khi nào và bao nhiêu lần? | Thử lại một GET tối đa 1 lần sau lỗi tạm thời | Không biến POST thành an toàn để phát lại |
| Concurrency | Có tối đa bao nhiêu request **đang thực hiện cùng lúc**? | Tối đa 3 request tới host staging | Không bảo đảm tối đa 3 request/giây |
| Rate | Có tối đa bao nhiêu request được **khởi tạo trong một khoảng thời gian**? | Tối đa 2 request/giây | Không giới hạn request tồn đọng nếu response chậm |

Nên cấu hình cả bốn với **ngân sách chung**. Retry cũng là request mới và **phải tiêu tốn quota tốc độ**; refresh token, request kiểm tra phiên và request do spider sinh ra cũng cần được tính đến nếu cùng sử dụng giới hạn của hệ thống.

## 2. Phân biệt các loại timeout

Một request không chỉ có một đồng hồ. Trong nhiều HTTP client và công cụ DAST, các tham số thời gian chờ có phạm vi riêng. Tên cài đặt chính xác phụ thuộc phiên bản và thành phần.

### 2.1. Các mốc thời gian trong một request

~~~mermaid
flowchart LR
    A[Chờ slot concurrency / rate] --> B[Kết nối TCP và TLS]
    B --> C[Gửi HTTP request]
    C --> D[Chờ byte phản hồi đầu tiên]
    D --> E[Đọc toàn bộ response]
    E --> F[Phân tích kết quả]
~~~

| Loại timeout | Giới hạn giai đoạn nào? | Dấu hiệu khi vượt ngưỡng |
|---|---|---|
| Connection timeout | Thiết lập kết nối tới đích, tùy HTTP client | Không kết nối được dù chưa nhận response ứng dụng |
| TLS/handshake timeout | Hoàn thành bắt tay TLS, nếu được hỗ trợ riêng | Kết nối không hình thành phiên TLS hợp lệ |
| Read/socket idle timeout | Chờ dữ liệu tiếp theo trên kết nối | Đầu ra bị gián đoạn quá lâu |
| Response/request deadline | Toàn bộ thao tác HTTP theo cách client định nghĩa | Request bị hủy khi đã vượt ngân sách chung |
| Queue/acquisition timeout | Chờ lấy connection hoặc slot trong worker pool | Chưa thực sự gửi request nhưng vẫn bị trễ |
| Scan/job timeout | Toàn bộ pha spider, active scan hoặc pipeline | Job kết thúc khi vẫn còn ca chưa hoàn thành |

**Phải đọc định nghĩa của công cụ đang dùng.** Có client định nghĩa timeout là thời gian chờ một lần đọc, không phải tổng thời gian nhận response. Có client chỉ có timeout tổng, hoặc bao gồm cả thời gian kết nối và TLS. Không tự gán tất cả các loại trong bảng vào một tùy chọn của ZAP.

### 2.2. Timeout phía scanner khác timeout phía server

Một request có thể bị từ chối ở nhiều tầng:

~~~text
DAST client -> reverse proxy -> gateway -> application -> database
   [15 s]         [20 s]       [30 s]       [10 s]
~~~

Các số trên **chỉ là ví dụ**. Nếu scanner đợi 15 giây còn ứng dụng mất 18 giây để hoàn thành, scanner có thể báo timeout dù ứng dụng vẫn đang thực hiện công việc. Nếu gateway hết hạn và trả **504 Gateway Timeout**, scanner nhận một HTTP response 504, không nhất thiết là lỗi timeout của HTTP client.

Một phản hồi **408 Request Timeout** thường liên quan server đã chờ client gửi request theo giới hạn của nó; nó không đồng nghĩa với việc scanner chờ response quá lâu. Cần phân biệt **HTTP status** với **lỗi kết nối/timeout do client phát sinh**.

### 2.3. Cảnh giác với endpoint trả chậm có chủ đích

Các chức năng export, báo cáo lớn, long polling, streaming hoặc xử lý bất đồng bộ có thời gian phản hồi khác API CRUD. Với một job trả **202 Accepted** và mã tác vụ, không nên giữ request mở vô hạn để chờ kết quả. Thường cần test riêng:

1. Gửi request tạo job đã được cho phép bằng dữ liệu giả.
2. Kiểm tra response 202, mã job và trạng thái ban đầu.
3. Poll endpoint trạng thái với **tần suất thấp và hạn mức tổng** theo hợp đồng.
4. Dừng khi job hoàn thành, thất bại hoặc hết deadline; ghi ca chưa hoàn tất rõ ràng.

Không tự động áp cùng timeout cho health endpoint, file download lớn, WebSocket và tác vụ nền. Đối với WebSocket, SSE hoặc streaming, cần bài kiểm thử đặc thù vì kết nối có thể tồn tại lâu một cách hợp lệ.

## 3. Chọn timeout từ độ trễ quan sát được

### 3.1. Thu số liệu cơ sở trước khi tăng tải

Trên **staging được phép**, trước tiên thử một tập GET/HEAD an toàn bằng đúng role và dữ liệu giả. Ghi:

- Số request và tỷ lệ thành công/lỗi/timeout.
- Thời gian kết nối, thời gian tới byte đầu tiên nếu client đo được, tổng thời gian response.
- Các percentiles **p50/p95/p99** và giá trị lớn nhất có quan sát.
- Phân bố riêng theo endpoint hoặc nhóm endpoint; tránh trộn endpoint 50 ms với export 15 giây thành một con số chung.
- Tải nền, health, mức CPU/DB nếu được cung cấp, thời điểm và bản deploy.

**p95 = 2 giây** nghĩa là khoảng 95% response trong **mẫu được đo** không chậm hơn 2 giây; không phải bảo đảm mọi request tương lai sẽ hoàn thành trong 2 giây. Với mẫu nhỏ, p99 đặc biệt kém ổn định. Khi cấu hình cần tính cả mạng CI, proxy, cold start, tác vụ nền và độ trễ do các phép scan khác tạo ra.

### 3.2. Ví dụ chọn ngân sách ban đầu

Giả sử quan sát nhóm endpoint đọc dữ liệu:

| Chỉ số đo trên staging | Kết quả minh họa |
|---|---:|
| p50 tổng response | 0,45 giây |
| p95 | 2,1 giây |
| p99 | 5,8 giây |
| Yêu cầu chậm nhất trong mẫu | 7,2 giây |
| Mục tiêu timeout tổng thử nghiệm | 12 giây |
| Timeout kết nối thử nghiệm | 3 giây |

Hai giá trị cuối là **lựa chọn ban đầu để kiểm chứng**, không phải công thức chung. Nếu endpoint có xử lý hợp lệ dài hơn, mạng CI thường chậm hoặc hệ thống có giới hạn riêng, cần điều chỉnh cùng người sở hữu dịch vụ. Khi tăng timeout, vẫn phải có **deadline toàn job** và giới hạn retry để tránh quét kéo dài vô hạn.

### 3.3. Tối ưu đúng vấn đề

| Triệu chứng | Không nên làm ngay | Hướng điều tra trước |
|---|---|---|
| p95 tăng khi nâng concurrency | Tăng timeout vô hạn | Giảm concurrency/rate; xem queue, DB pool và tải hệ thống |
| Nhiều connection timeout | Thêm hàng chục retry | Kiểm tra mạng, DNS, proxy, TLS, giới hạn kết nối |
| 504 từ gateway ở cùng endpoint | Coi là lỗi client timeout | Đối chiếu gateway timeout, backend log và công việc xử lý |
| GET chậm nhưng 202/job có trạng thái riêng | Mở một request chờ hàng phút | Chuyển sang test bất đồng bộ/poll có quota |
| Chỉ vài endpoint thường xuyên chậm | Nâng timeout cho mọi API | Phân nhóm endpoint với ngân sách phù hợp |
| Timeout tăng sau thay đổi phiên | Chỉ nâng thời gian chờ | Xác minh scanner không đang lặp login/refresh hoặc chạy sai role |

**Độ trễ đo được không được dùng để hợp thức hóa tác động ngoài phạm vi.** Nếu môi trường đã có dấu hiệu quá tải, giảm tốc hoặc dừng quét và phối hợp với owner, thay vì tăng timeout rồi tiếp tục đẩy request.

## 4. Retry là phép thực hiện lại, không chỉ là “chờ thêm”

### 4.1. Retry có thể tạo tác dụng phụ

Ví dụ một endpoint tạo đơn hàng:

~~~http
POST /api/orders HTTP/1.1
Host: app-staging.example.test
Content-Type: application/json

{"productId":"SKU-TEST","quantity":1}
~~~

Giả sử server đã tạo đơn nhưng kết nối bị ngắt trước khi client nhận response. Nếu scanner **tự gửi lại POST**, có thể tạo thêm một đơn. Lỗi timeout không chứng minh server chưa xử lý. Vì vậy không được tự động retry những request có khả năng tạo, sửa, gửi thông báo, thanh toán hoặc xóa dữ liệu.

### 4.2. Safe, idempotent và “retry được” là các khái niệm khác nhau

| HTTP method | Thuộc tính ngữ nghĩa thường gặp | Quyết định retry với DAST |
|---|---|---|
| GET | Safe và idempotent theo thiết kế HTTP | Có thể retry hạn chế khi endpoint thực sự chỉ đọc, phù hợp scope |
| HEAD | Safe và idempotent | Tương tự GET, nhưng phải kiểm tra behavior của server |
| OPTIONS | Safe và idempotent | Có thể dùng kiểm tra hợp đồng; không suy ra quyền gửi mọi method |
| PUT | Idempotent theo ngữ nghĩa HTTP | **Không tự động retry** nếu tạo/sửa dữ liệu ngoài kế hoạch hoặc không chắc server tuân thủ |
| DELETE | Idempotent theo ngữ nghĩa HTTP | Không tự động retry trong quét chung; vẫn có tác động xóa thật |
| POST | Không được bảo đảm idempotent | Chỉ retry nếu có cơ chế idempotency được ứng dụng hỗ trợ và quyền test rõ ràng |
| PATCH | Không có bảo đảm idempotent chung | Chỉ retry sau khi biết rõ ngữ nghĩa và cơ chế chống lặp |

**Idempotent không có nghĩa không gây tác động:** gửi DELETE hai lần có thể cho trạng thái tài nguyên cuối giống lần đầu nhưng lần đầu đã xóa tài nguyên. Cũng cần nhớ một ứng dụng có thể triển khai sai ngữ nghĩa GET và kích hoạt tác vụ khi nhận request. Do đó, trước khi cho phép crawler/DAST tự động retry, phải **phân loại endpoint theo hành vi thực tế**, không chỉ theo tên method.

### 4.3. Idempotency key và kiểm soát chống gửi trùng

Một số API tạo giao dịch hỗ trợ **Idempotency-Key** hoặc cơ chế tương đương: client cung cấp khóa cố định cho một thao tác logic, server lưu kết quả và tránh thực hiện lại khi nhận cùng khóa trong phạm vi/quy tắc đã định.

~~~http
POST /api/test-orders HTTP/1.1
Host: app-staging.example.test
Idempotency-Key: test-run-order-0001
Content-Type: application/json

{"productId":"SKU-TEST","quantity":1}
~~~

Ví dụ chỉ có ý nghĩa khi server **thực sự hỗ trợ và kiểm tra** idempotency key; thêm một header tùy ý không tự làm POST an toàn. Retry phải dùng **cùng khóa cho cùng thao tác logic**, không phát sinh khóa mới cho từng lần gửi lại. Dù có key, vẫn cần dữ liệu giả, hạn mức, phép thử chuyên biệt và kiểm tra kết quả cuối.

## 5. Phân loại lỗi trước khi quyết định retry

| Kết quả | Nguyên nhân có thể | Cách xử lý đề xuất |
|---|---|---|
| Kết nối không thành công trước khi gửi request | DNS, TCP, TLS, mạng/route | Có thể retry hạn chế với phép thử an toàn; điều tra lỗi cấu hình |
| Timeout sau khi đã gửi request | Không rõ server có xử lý hay chưa | Không tự gửi lại thao tác có tác dụng phụ |
| 408 Request Timeout | Server không nhận request đầy đủ đúng hạn, hoặc policy tầng trung gian | Xem method, điều kiện kết nối và retry budget |
| 429 Too Many Requests | Rate limit/quota đang bảo vệ service | Tôn trọng Retry-After nếu có, giảm tốc độ, tránh retry dồn dập |
| 502 Bad Gateway | Gateway nhận lỗi từ upstream | Có thể tạm thời; điều tra backend, giới hạn retry an toàn |
| 503 Service Unavailable | Service bận, bảo trì hoặc không khả dụng | Tôn trọng Retry-After, giảm tải hoặc dừng theo policy |
| 504 Gateway Timeout | Upstream không trả lời đúng hạn | Điều tra độ trễ; request có thể vẫn xử lý phía sau |
| 500 Internal Server Error | Lỗi ứng dụng chưa rõ nguyên nhân | Không mặc định retry; giữ bằng chứng và xem mức tác động |
| 400/404/405/422 | Đầu vào sai, thiếu route, method không hợp lệ, validation | Thường không sửa được bằng retry y hệt |
| 401 Unauthorized | Thiếu/hết hạn/sai token hoặc chính sách auth | Kiểm tra phiên, refresh theo luồng được phép; không gửi lại hàng loạt |
| 403 Forbidden | Thiếu quyền, CSRF, WAF/policy hoặc tenant | Không retry để “vượt” chính sách; xác minh role/CSRF |
| 409 Conflict | Xung đột nghiệp vụ hoặc trạng thái tài nguyên | Điều tra trạng thái, không retry mù |

Trong tình huống 429/503, **Retry-After** có thể là số giây hoặc ngày giờ HTTP. Phải parse đúng định dạng được server trả, đối chiếu đồng hồ nếu là HTTP-date và tôn trọng mức chờ trong ngân sách được phê duyệt. Nếu thời điểm chờ vượt deadline toàn scan, đánh dấu ca **BLOCKED_THROTTLED** hoặc chưa hoàn tất thay vì lờ đi và gửi tiếp.

### 5.1. Exponential backoff và jitter

Với lỗi **được phép retry**, lịch chờ có thể tăng theo cấp số nhân:

~~~text
base_delay = 1 giây
backoff_cap = 8 giây
max_retries = 2   # tối đa 2 lần gửi lại sau lần đầu

delay_before_retry_1 = min(8, 1 * 2^0) = 1 giây
delay_before_retry_2 = min(8, 1 * 2^1) = 2 giây
~~~

**Jitter** thêm thành phần ngẫu nhiên có giới hạn vào lịch chờ để nhiều worker không retry cùng một thời điểm. Các số trên chỉ minh họa. Lịch thực tế phải tôn trọng Retry-After, giới hạn theo role/host, deadline và cửa sổ được phép kiểm thử; jitter không cho phép retry sớm hơn một chỉ thị chờ bắt buộc của server.

Một công thức ví dụ cho lỗi tạm thời **không có Retry-After**:

~~~text
delay = random_between(0, min(backoff_cap, base_delay * 2^attempt))
~~~

Khi server yêu cầu chờ đến một thời điểm cụ thể, phải bảo đảm request tiếp theo **không được gửi trước thời điểm đó**. Nếu nhiều yêu cầu đồng thời cùng bị 429, nên giảm tốc độ cho **bộ điều phối chung** thay vì từng worker tự retry độc lập.

### 5.2. Retry budget

Giả sử scanner có **100 request gốc**. Nếu mỗi request được phép retry tối đa 2 lần, số request có thể tăng tới **300** trong trường hợp xấu nhất. Điều đó làm tăng tải và kéo dài thời gian quét đáng kể.

Do đó đặt cả:

- **Max retries per eligible request**: ví dụ không quá 1–2 lần, tùy chính sách.
- **Total retry budget**: số retry bổ sung tối đa trong toàn job hoặc mỗi host/role.
- **Total job deadline**: hết thời gian thì đánh dấu các ca còn lại chưa hoàn thành.
- **Stop threshold**: số 429, 503, timeout hoặc dấu hiệu lỗi vượt ngưỡng phải giảm tải/dừng.
- **Rate accounting**: mọi lần retry vẫn bị giới hạn bởi rate limiter.

Nếu hết retry budget, kết quả là **INCONCLUSIVE/NOT_TESTED đầy đủ**, không được chuyển thành PASS chỉ vì công cụ không tìm thấy finding.

## 6. Concurrency: số request đang thực hiện đồng thời

**Concurrency = số request in flight**, tức là đã được bắt đầu nhưng chưa kết thúc. Với client DAST, có thể có số worker tổng, số kết nối mỗi host, thread riêng cho spider/active scan, hoặc job chạy song song từ nhiều runner CI.

Ví dụ minh họa:

~~~text
Host staging: tối đa 3 request đang chờ phản hồi

t=0s  Request A (2.0s)   [đang chạy]
      Request B (0.5s)   [đang chạy]
      Request C (1.0s)   [đang chạy]
      Request D          [đợi slot]

t=0.5s Request B xong -> D bắt đầu
~~~

Concurrency cao có thể tăng throughput khi server có thời gian chờ I/O, nhưng cũng có thể tạo xếp hàng tại application thread pool, DB connection pool, gateway hoặc storage. Thời gian đáp ứng tăng khi có nghẽn; lúc đó tăng concurrency có thể khiến **throughput không tăng mà lỗi tăng**.

### 6.1. Ước lượng bằng quan hệ giữa throughput và độ trễ

Trong hệ thống ổn định, có thể tham khảo quan hệ xấp xỉ:

~~~text
số request in flight trung bình
    ~= throughput trung bình (request/giây)
       * thời gian một request ở trong hệ thống (giây)
~~~

Ví dụ nếu response trung bình mất **1,2 giây**, muốn duy trì **2 request/giây** thì số request in flight trung bình khoảng **2,4**. Cấu hình tối đa **3** có thể là điểm thử ban đầu, nhưng **không bảo đảm** ứng dụng đạt throughput đó: endpoint có độ trễ khác nhau, quá trình xếp hàng và giới hạn của server có thể thay đổi mọi giả định.

Không dùng công thức như một lý do tự động tăng tải production. Điều chỉnh phải dựa vào dữ liệu của **môi trường được phê duyệt** và phản hồi của chủ dịch vụ.

### 6.2. Tách các hạn mức đồng thời

| Phạm vi giới hạn | Lợi ích | Ví dụ cần cân nhắc |
|---|---|---|
| Toàn job DAST | Giảm tải tổng do scanner tạo | Spider và active scan không chạy chồng tự do |
| Theo host/service | Tránh một host chậm chiếm mọi worker | app-staging và api-staging có hạn mức riêng |
| Theo endpoint nhạy cảm | Tránh đồng thời nhiều tác vụ nặng | /api/reports/export hoặc upload |
| Theo account/session | Giảm race session/token/CSRF | Một user test không bị đăng xuất bởi worker khác |
| Theo loại thao tác | Phân biệt GET và thao tác tạo/sửa/xóa | Không cho active scan tự thử hàng loạt POST |
| Theo môi trường | Tránh nhiều pipeline đẩy tải cùng lúc | Các PR chạy đồng thời chung một staging |

**Một cấu hình concurrency=3 ở từng job không có nghĩa toàn staging chỉ nhận 3 request cùng lúc** nếu năm job CI chạy song song. Nên có điều phối hoặc lịch chạy tổng cho môi trường chia sẻ.

## 7. Rate limit: kiểm soát tốc độ gửi

Rate limit thường biểu diễn bằng **request/giây**, **request/phút** hoặc quota theo user/token, endpoint, IP, application. Cần phân biệt hạn mức mà **scanner tự tuân thủ** với hạn mức do **server áp đặt**.

**Ví dụ:** concurrency=3, trung bình một request mất 0,1 giây. Nếu cứ có slot trống là gửi tiếp, scanner có thể phát sinh hàng chục request/giây; concurrency=3 **không hề đảm bảo mức 2 request/giây**. Vì vậy cần rate limiter độc lập.

### 7.1. Token bucket ở mức khái niệm

Một **token bucket** giới hạn tốc độ dài hạn nhưng có thể cho phép một ít burst đã được phê duyệt:

~~~text
bucket_capacity = 2 request
refill_rate = 2 token/giây

Trước mỗi request:
  xin 1 token từ bucket dành cho host/role
  nếu không đủ: chờ
  khi có token và còn slot concurrency: mới gửi request
~~~

Với DAST trên staging nhạy cảm, có thể đặt burst capacity nhỏ hoặc không cho burst lớn. Một số công cụ dùng **delay giữa các request** thay vì token bucket; điều đó chỉ gần tương đương giới hạn rate trong một số điều kiện và khi nhiều worker cùng chạy có thể tạo tốc độ tổng cao hơn mong đợi.

### 7.2. Hạn mức nào đang bị áp dụng?

| Tín hiệu | Cách diễn giải cẩn trọng |
|---|---|
| 429 với Retry-After | Server đang yêu cầu giảm/tạm dừng theo quota/policy |
| Header RateLimit-* hoặc X-RateLimit-* | Có thể cung cấp quota/reset; tên và ý nghĩa tùy hệ thống |
| 403 từ WAF sau nhiều request | Có thể là phát hiện bot, policy quyền hoặc cấu hình bảo vệ khác |
| Kết nối bị reset hoặc 503 | Không tự mặc định là rate limit; có thể là lỗi hạ tầng |
| Response time tăng mạnh khi tăng tốc | Có thể nghẽn ứng dụng; cần xem thêm health/metrics |

**Rate limit của server có thể tính theo IP, cookie, user, token, endpoint hoặc nhóm API.** Nhiều account test không có nghĩa hạn mức được chia đều hoặc được phép nhân lên. Không chia request qua nhiều IP/tài khoản để né rate limit; hãy phối hợp với owner về ngân sách và phạm vi.

### 7.3. Giảm tốc theo phản hồi thực tế

Một chiến lược thận trọng:

1. Bắt đầu với mức request thấp đã được phê duyệt.
2. Đo latency, success rate, 429/5xx và tình trạng session.
3. Khi ổn định, chỉ thay đổi **một tham số mỗi lượt** và so sánh.
4. Nếu nhiều 429 xuất hiện, giảm rate và tôn trọng Retry-After; không tăng concurrency.
5. Nếu p95/p99 tăng mà rate chưa đổi, xem hệ thống bị nghẽn hay đang có job khác.
6. Nếu service quá tải hoặc owner yêu cầu dừng, **dừng thử nghiệm** và ghi các ca chưa hoàn thành.

## 8. Kết hợp bốn tham số trong một ngân sách quét

### 8.1. Ví dụ tính thời gian thấp nhất theo rate

Giả sử kế hoạch staging có:

- **600 endpoint/method/role cases** đã được duyệt để thực hiện.
- Trung bình **2 request** cho mỗi ca, gồm kiểm tra trước/sau hoặc dữ liệu test an toàn.
- Tổng dự kiến **1.200 request gốc**, chưa tính refresh, xác minh phiên và retry.
- Rate tối đa **2 request/giây** cho host ứng dụng.
- Concurrency ban đầu **3** và độ trễ response trung bình quan sát khoảng **1,2 giây**.

Giới hạn rate cho ta thời gian gửi tối thiểu về lý thuyết:

~~~text
1.200 request / 2 request mỗi giây = 600 giây = 10 phút
~~~

Đây **không phải thời gian hoàn tất job**: còn thời gian response của request cuối, chờ queue, thao tác login, refresh, Retry-After, backoff, phân tích kết quả và các ca bị chặn. Concurrency=3 với latency trung bình 1,2 giây gợi ý throughput xấp xỉ 2,5 request/giây nếu không có giới hạn khác; **rate cap 2 request/giây** sẽ là một giới hạn chặt hơn trong ví dụ ổn định này.

Nếu tăng retry lên trung bình **10% request gốc**, riêng việc gửi thêm khoảng 120 request đã cần ít nhất khoảng **60 giây** ở cùng rate, chưa kể thời gian chờ backoff. Vì thế phải tính cả retry và refresh vào ngân sách.

### 8.2. Một cấu hình mẫu minh họa

~~~yaml
# MẪU HỢP ĐỒNG KIỂM THỬ - KHÔNG PHẢI YAML ZAP CHẠY TRỰC TIẾP
environment: staging
application_origin: "https://app-staging.example.test"
approved_methods: [GET, HEAD]
identity: MEMBER_TEST
request_budget:
  per_host_rate_per_second: 2
  burst_capacity: 2
  per_host_concurrency: 3
  per_identity_concurrency: 2
timeouts:
  connection_seconds: 3
  request_total_seconds: 12
  scan_total_minutes: 45
retry_policy:
  allowed_methods: [GET, HEAD]
  max_retries_per_request: 1
  total_retry_budget: 100
  backoff_base_seconds: 1
  backoff_cap_seconds: 8
  honor_retry_after: true
stop_conditions:
  - "Repeated 429 or Retry-After beyond scan deadline"
  - "Sustained 5xx/timeout above approved threshold"
  - "Identity check failed and session cannot be recovered"
  - "Service owner requests stop"
report:
  classify_blocked: true
  capture_auth_state: true
  record_tool_and_revision: true
~~~

**Đây là cấu trúc policy để thảo luận và triển khai**, không được coi là schema của OWASP ZAP Automation Framework. Nếu dùng ZAP, cần ánh xạ từng yêu cầu sang những tùy chọn thực sự được phiên bản ZAP/add-on, HTTP client, reverse proxy hoặc bộ điều phối CI hỗ trợ. Một số kiểm soát toàn môi trường hoặc retry có điều kiện cần được triển khai ngoài công cụ scanner.

## 9. Điều chỉnh OWASP ZAP mà không nhầm các tầng cấu hình

### 9.1. Những pha có đặc tính lưu lượng khác nhau

| Pha | Nguồn request | Điều cần quản lý |
|---|---|---|
| Proxy/manual browsing | Người dùng/test harness tương tác | Tốc độ và phạm vi do người thao tác quyết định |
| Traditional/AJAX spider | Crawler duyệt liên kết, form, JavaScript | Phạm vi context, số worker, độ sâu, delay, session |
| API import (OpenAPI, v.v.) | Spec cung cấp route/method | Phân biệt import mô tả với request thực sự được gửi |
| Active scan | Công cụ tạo những biến thể request kiểm thử | Chính sách, số luồng, độ mạnh kiểm tra, delay, rate, giới hạn hành vi |
| Passive scan | Phân tích response đã có | Bản thân phân tích thụ động không cần gửi payload mới, nhưng nguồn traffic vẫn có thể tạo tải |
| Auth/session check | Login, refresh, endpoint /api/me | Bảo vệ secret, giới hạn login, không chặn nhầm vì 401/302 |

Không để **spider, active scan, các API test riêng và nhiều pipeline CI** chạy tự do cùng lúc rồi chỉ giới hạn từng thành phần riêng lẻ. Tổng tải tới host mới là mức cần kiểm soát.

### 9.2. Cách chuyển chính sách thành cấu hình thực tế

Trước khi chạy:

1. **Khóa scope trong context**: host, scheme, đường dẫn được phép, exclude endpoint phá hủy dữ liệu và IdP ngoài phạm vi active scan.
2. **Phân loại endpoint**: chỉ đọc, có tác dụng phụ, job chậm, upload/download, login/refresh.
3. **Kiểm tra tùy chọn phiên bản**: ở Spider, AJAX Spider, Active Scan, Network/HTTP Client và Automation Framework; tên trường, đơn vị và giới hạn có thể khác nhau.
4. **Đặt mức đồng thời nhỏ trước**: per host và per user nếu tầng triển khai hỗ trợ; tránh đẩy quá tải DB/IdP.
5. **Đặt rate cap tổng**: nếu một job không hỗ trợ rate limiter chung, dùng gateway/bộ điều phối được phê duyệt, hoặc thiết kế các pha tuần tự có delay đủ bảo thủ.
6. **Chọn timeout riêng cho API đọc và job chậm**: nhớ timeout của HTTP client khác deadline toàn job.
7. **Đặt retry policy có kiểm soát**: không tự động retry mọi mã lỗi; proxy/gateway/HTTP client bên dưới có thể đã có retry riêng, phải tránh lặp không biết.
8. **Chạy smoke thử trên fixture**: xác minh request thực, header auth, role, status, latency và số request theo thời gian.

**Không giả định có một nút cấu hình ZAP duy nhất điều chỉnh đồng thời timeout, retry, concurrency và rate cho mọi loại traffic.** Hành vi có thể khác giữa các scanner, phiên bản add-on, script và các công cụ bao quanh. Điều quan trọng là đo lưu lượng gửi ra thật và báo được giới hạn đã áp dụng.

### 9.3. Active scan và mức độ kiểm thử

Trong ZAP, mức độ/độ mạnh kiểm thử của một rule có thể ảnh hưởng **số biến thể payload và số request**; một thay đổi về attack strength không tương đương chỉ tăng concurrency. Tăng độ bao phủ kiểm tra cũng có thể làm tổng request tăng rất nhiều dù rate/timeout giữ nguyên.

Khi điều chỉnh, cần ghi:

- Bộ rule/scan policy, phiên bản ZAP và add-on liên quan.
- Context, exclude, loại auth và danh tính test.
- Số URL/route, method và tham số thực sự được quét.
- Request count, retry count, concurrency quan sát, rate, thời lượng và các lỗi.
- Các phép kiểm thử bị loại vì có tác động hoặc vì không có quyền.

### 9.4. Quan sát request thực thay vì chỉ đọc giá trị cấu hình

Một job được đặt concurrency=3 nhưng có một công cụ khác gửi request song song vẫn có thể vượt tải dự kiến. Một retry ở tầng proxy có thể tăng số lượt vào backend dù scanner không chủ động retry. Nên xem access log/metrics của staging **nếu được cung cấp** và đối chiếu với trace của scanner, không chỉ đọc biểu mẫu cấu hình.

## 10. Quy trình tinh chỉnh có kiểm soát

### Bước 1 — Cố định môi trường, dữ liệu và quyền

Xác nhận staging, host, tenant, account test, phương thức được phép và khung thời gian. Không dùng tài khoản sản xuất hoặc dữ liệu khách hàng để đo tải. Có chủ dịch vụ chịu trách nhiệm dừng thử nghiệm nếu health suy giảm.

### Bước 2 — Thực hiện baseline chậm

Chạy một tập endpoint chỉ đọc đủ đại diện, một lượng nhỏ request, concurrency thấp và rate thấp. Ghi p50/p95/p99, lỗi kết nối, HTTP status, tình trạng session và độ bao phủ.

Ví dụ đo một request GET duy nhất bằng curl trên môi trường được phép:

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 \
  --write-out 'http=%{http_code} connect=%{time_connect}s first_byte=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://app-staging.example.test/api/health'
~~~

Lệnh trên chỉ đo **một request**, không tạo dữ liệu thống kê p95/p99 đáng tin. Dùng tập mẫu và công cụ đo phù hợp để tổng hợp; một phản hồi 200 vẫn cần kiểm tra có thực sự từ endpoint mục tiêu không. Với API yêu cầu auth, không in token trong command history hoặc artifact.

### Bước 3 — Đặt timeout theo nhóm endpoint

Tách API đọc nhanh, truy vấn lớn, download và job bất đồng bộ. Đặt ngưỡng có dự phòng, đồng thời giữ deadline tổng của pha và job. Nếu phải tăng timeout liên tục để quét “không lỗi”, xem lại hiệu năng và tải trước.

### Bước 4 — Kiểm soát concurrency và rate

Bắt đầu từ mức thấp được phê duyệt, tăng từng bước nhỏ **một tham số tại một thời điểm**. Đo lại throughput, latency, 429, 5xx, lỗi session và health. Khi p95 tăng quá mức chấp nhận hoặc xuất hiện 429, giảm tải/dừng theo chính sách thay vì đẩy thêm worker.

### Bước 5 — Thêm retry cho lỗi tạm thời thực sự phù hợp

Chỉ retry với phép thử đã xác nhận an toàn, giới hạn số lần và tổng quota, dùng backoff + jitter, tôn trọng Retry-After. Không retry mù POST, PATCH, DELETE hoặc các workflow gây tác động; với lỗi auth hãy phục hồi phiên trước rồi đánh giá có thể tiếp tục ca đó hay không.

### Bước 6 — Ghi kết quả với nhãn đúng

Mỗi ca nên có **PASS**, **FAIL**, **BLOCKED_TIMEOUT**, **BLOCKED_THROTTLED**, **BLOCKED_AUTH**, **INCONCLUSIVE** hoặc **NOT_RUN** tùy policy. Các ca không hoàn tất vì timeout/throttle không được tính là “không có lỗ hổng”.

### Bước 7 — So sánh thay đổi có bằng chứng

Khi sửa timeout/rate/concurrency/retry, cố gắng giữ cố định bản deploy, bộ endpoint và tài khoản test để so sánh. Nếu đổi nhiều thứ cùng lúc, không thể quy kết kết quả cải thiện hoặc lỗi tăng cho một tham số duy nhất.

## 11. Triage lỗi scanner và cảnh báo bảo mật

### 11.1. Những kết luận sai thường gặp

| Tình huống | Kết luận sai | Kết luận có căn cứ hơn |
|---|---|---|
| Scan báo 0 alert nhưng nhiều timeout | Ứng dụng sạch lỗi | Có nhiều ca chưa được quan sát đủ |
| 429 được retry hàng chục lần | Hệ thống có hàng chục lỗi khác nhau | Có thể là một giới hạn bảo vệ bị scanner liên tục kích hoạt |
| 504 xuất hiện khi concurrency cao | Ứng dụng luôn không khả dụng | Cần phân biệt hành vi ở tải đã phê duyệt với trạng thái quá tải do scanner |
| 403 trong một phiên đã hết hạn | Phân quyền đúng | Có thể là session/CSRF/WAF; xác minh danh tính và policy |
| Spider hoàn tất trong thời gian ngắn | Đã duyệt hết API | Chưa đối chiếu spec, role, route và URL thực |
| Retry POST sau timeout nhận 201 lần hai | Lần đầu chắc chắn thất bại | Lần đầu có thể đã tạo dữ liệu; phải kiểm tra idempotency và trạng thái |
| Tăng timeout làm giảm số error | Tất cả lỗ hổng đều đã được sửa | Có thể chỉ giảm false alarms do client chờ quá ngắn |

### 11.2. Khi nào cần mở finding?

Một **HTTP 500** hoặc **504** có thể là vấn đề độ ổn định hoặc thiếu kiểm soát tài nguyên, nhưng **không tự là lỗ hổng bảo mật**. Để lập finding liên quan DoS/availability phải xác định tác động, tính hợp lệ của tải trong phạm vi, khả năng tái hiện có kiểm soát và các giới hạn dự kiến của hệ thống; không dùng tăng tải vô hạn để “chứng minh”.

Ngược lại, **không có alert** khi phần lớn request bị rate limiting hoặc mất xác thực không phải bằng chứng an toàn. Chỉ những ca được quan sát trong điều kiện hợp lệ mới có cơ sở đánh giá.

### 11.3. Một mẫu bằng chứng cho ca timeout

~~~yaml
test_case_id: DAST-GET-REPORTS-001
environment: staging
deployment_revision: "<COMMIT_SHA>"
endpoint: "GET /api/reports"
identity: MEMBER_TEST
configured_limits:
  connection_timeout_seconds: 3
  request_timeout_seconds: 12
  rate_per_second: 2
  concurrency_per_host: 3
observed:
  client_result: "request timeout"
  response_received: false
  attempts: 2
  retry_reason: "approved safe GET transient failure"
  total_elapsed_seconds: 27
classification: BLOCKED_TIMEOUT
next_action: "Check gateway/backend latency; do not mark passed"
~~~

Đây là **hồ sơ minh họa**, không phải bằng chứng từ một lần quét thật hay schema ZAP. Thời gian tổng 27 giây chỉ là con số minh họa gồm các lần chờ và backoff; không suy rằng hai lần timeout 12 giây nhất thiết luôn tạo ra 27 giây đúng.

## 12. Tích hợp DAST và SAST trong CI/CD

### 12.1. SAST cung cấp bối cảnh cho điều chỉnh DAST

Semgrep và CodeQL không thay cho phép đo độ trễ, nhưng giúp tìm những đoạn mã liên quan:

- API route có khả năng gây tác động: upload, export, tạo đơn, xóa, callback.
- Thao tác tốn tài nguyên: giải nén, đọc file lớn, gọi dịch vụ ngoài, truy vấn dữ liệu phức tạp.
- Retry ở client/server, vòng lặp gọi API, cấu hình timeout, HTTP client và circuit breaker.
- Login, refresh token, CSRF, phân quyền và session timeout có thể ảnh hưởng scanner.

Một cảnh báo SAST về vòng lặp hoặc API nhạy cảm là **gợi ý điều tra**, không tự chứng minh hiệu năng của endpoint. DAST thử trong môi trường và tải hợp lệ giúp đối chiếu hành vi; phép test hiệu năng chuyên dụng có thiết kế riêng mới nên đảm nhiệm load/stress testing. **Không biến DAST bảo mật thành thử tải ngoài kế hoạch.**

### 12.2. Các pha CI/CD minh họa

~~~mermaid
flowchart TD
    A[Pull request / release] --> B[SAST + review endpoint có tác động]
    B --> C[Deploy staging và dữ liệu giả]
    C --> D[Verify scope, auth và baseline latency]
    D --> E[DAST với timeout, retry, concurrency và rate đã duyệt]
    E --> F{Health / 429 / timeout trong hạn mức?}
    F -->|Có| G[Tiếp tục và kiểm tra phiên]
    F -->|Không| H[Giảm tốc hoặc dừng; đánh dấu ca blocked]
    G --> I[Đối chiếu coverage và triage findings]
    H --> I
    I --> J[Gate theo policy và lưu artifact]
~~~

Một pipeline thực tế nên lưu:

| Nhóm thông tin | Cần lưu |
|---|---|
| Phạm vi | Host, scheme, route/method, role, đối tượng test và hành vi được phép |
| Phiên bản | Commit, bản deploy, ZAP/add-on, rule/policy, cấu hình gateway liên quan |
| Tham số | Timeout từng loại, retry eligibility/budget, concurrency, rate/burst và deadline |
| Số liệu vận hành | Requests, duration, p50/p95/p99, 429, 5xx, client timeout, retry count |
| Trạng thái phiên | Login/refresh thành công, thời điểm mất xác thực, ca bị ảnh hưởng |
| Kết quả kiểm thử | PASS/FAIL/BLOCKED/INCONCLUSIVE và coverage có mẫu số rõ |
| Bằng chứng | Request/response đã che bí mật, log/metric được phép chia sẻ, owner và lý do triage |

### 12.3. Đặt điều kiện dừng và gate đúng

- **Dừng ngay** nếu vượt phạm vi, tác động dữ liệu ngoài kế hoạch hoặc chủ hệ thống yêu cầu.
- **Dừng/giảm tải** khi lỗi 429/503 tăng kéo dài, response time hoặc health vượt ngưỡng thống nhất.
- **Dừng ca authenticated** khi mất phiên mà không thể phục hồi đúng user/role/tenant.
- **Không gate theo 0 alert đơn lẻ**: cần điều kiện login hợp lệ, coverage tối thiểu và không có nhiều ca blocked.
- **Không xóa dấu vết ca chưa hoàn thành** chỉ để pipeline hiển thị xanh; cần owner và kế hoạch xử lý.

### 12.4. Các profile vận hành

| Profile | Mục đích | Thiết kế hợp lý |
|---|---|---|
| PR smoke | Phát hiện hồi quy chính trên ít endpoint | Tập nhỏ an toàn, rate thấp, thời gian ngắn, retry hạn chế |
| Nightly scoped | Bao phủ sâu hơn trên staging | Phạm vi được duyệt, giới hạn tải, tài khoản test, đủ thời gian cho test và triage |
| Integration workflow | Kiểm tra POST/PATCH hoặc job bất đồng bộ | Fixture cô lập, idempotency khi được hỗ trợ, kiểm soát tác động và cleanup |
| Resilience/load test riêng | Đánh giá tải và giới hạn phục vụ | Kế hoạch chuyên biệt, quan sát hệ thống và phê duyệt riêng; không tự trộn vào DAST |

Các profile phải dùng **cùng quy tắc phân loại bằng chứng**. Một PR smoke hoàn tất không thay cho nightly scan; một nightly có nhiều ca BLOCKED vẫn không thể báo “đã kiểm tra mọi chức năng”.

## 13. Bài thực hành: tinh chỉnh một lượt ZAP trên staging

**Bối cảnh:** Nhóm DEVSECOPS_SAST_DAST được phép kiểm thử host staging **app-staging.example.test** bằng tài khoản MEMBER_TEST, dùng dữ liệu giả. Các API GET/HEAD thuộc phạm vi; POST tạo đơn chỉ được phép trong integration test riêng. Gateway áp quota theo tài khoản; nhóm vận hành yêu cầu không ảnh hưởng hệ thống staging đang dùng chung.

### Nhiệm vụ A — Chẩn đoán dữ liệu ban đầu

Ở một lượt smoke có **concurrency=8**, không giới hạn rate và timeout tổng 5 giây:

| Quan sát | Số liệu minh họa |
|---|---:|
| Số request | 400 |
| 2xx hợp lệ | 278 |
| 429 | 60 |
| 5xx | 12 |
| Timeout từ HTTP client | 50 |
| p95 của những response nhận được | 4,2 giây |

Hãy chỉ ra vì sao **400 request đã gửi** không đồng nghĩa **400 phép thử hợp lệ**. Trình bày ba lý do cần đo lại tại rate/concurrency thấp trước khi nâng timeout.

### Nhiệm vụ B — Đề xuất profile kiểm thử

Giả sử owner đồng ý thử trước **rate 2 request/giây**, **concurrency 3**, timeout kết nối 3 giây và timeout tổng 12 giây, tối đa **1 retry** cho GET/HEAD khi lỗi tạm thời phù hợp. Hãy mô tả:

1. Một bộ giới hạn áp cho toàn bộ host, kể cả retry.
2. Những tình huống phải giảm tốc hoặc dừng.
3. Cách xác minh tài khoản vẫn đăng nhập trong lượt quét.
4. Cách ghi phiên bản cấu hình, số request và thời gian để so sánh.

### Nhiệm vụ C — Tình huống retry nguy hiểm

~~~text
10:01:00 POST /api/orders (dữ liệu thử) gửi đến server
10:01:12 HTTP client báo request timeout
10:01:13 Scanner tự retry POST /api/orders
10:01:14 Server trả 201 Created
~~~

**Câu hỏi:** Có thể kết luận lần POST đầu thất bại không? Nếu server hỗ trợ idempotency key, cần kiểm tra những điều kiện nào trước khi cho phép retry? Khi không có bảo đảm idempotency, nên xử lý ca này ra sao?

### Nhiệm vụ D — Xử lý 429 và Retry-After

Giả sử API trả:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/json

{"error":"rate_limit_exceeded"}
~~~

Tại thời điểm đó còn **20 giây** trước deadline quét. Có nên gửi lại sau 5 giây hoặc tăng concurrency để bù tiến độ không? Nêu trạng thái nên ghi và lý do.

### Nhiệm vụ E — Tính ngân sách

Một đợt có **600 ca**, cần trung bình hai request gốc/ca, rate tối đa 2 request/giây. Hỏi thời gian lý thuyết tối thiểu để **khởi tạo** 1.200 request là bao nhiêu, chưa tính delay/refresh/retry? Nếu 10% request gốc phải retry một lần, phần gửi bổ sung cần ít nhất khoảng bao lâu trong điều kiện rate không đổi?

### Nhiệm vụ F — Phân loại kết quả

Có 120 ca trong ma trận. 70 PASS, 8 FAIL, 16 BLOCKED_TIMEOUT, 12 BLOCKED_THROTTLED, 14 NOT_RUN. Tính tỷ lệ ca có bằng chứng hợp lệ. Tại sao không thể tuyên bố 120 ca đã được kiểm thử đầy đủ chỉ vì job ZAP trả exit code 0?

### Gợi ý đáp án

1. **A:** 429 cho thấy cần đánh giá quota; 5xx có thể liên quan tải nhưng chưa đủ kết luận bảo mật; 50 request timeout thiếu response hợp lệ. Concurrency và rate chưa được tách nên có thể đã gây quá tải. Cần đo baseline ở tải thấp để biết độ trễ bình thường.
2. **B:** Duy trì rate cap tổng 2 request/giây và tối đa 3 in-flight, thêm giới hạn per-identity nếu cần; mọi retry qua rate limiter. Theo dõi 429/5xx/p95 và checkpoint /api/me; dừng/giảm tốc theo policy. Lưu cấu hình và bản deploy để so sánh.
3. **C:** Timeout không chứng minh server chưa tạo đơn. Retry POST chỉ khi ứng dụng có hợp đồng idempotency được kiểm chứng, dùng đúng cùng key và dữ liệu giả, có quyền thử. Nếu không, đánh dấu **INCONCLUSIVE**, tra trạng thái giao dịch và không tự gửi lại.
4. **D:** Không gửi sau 5 giây, không tăng tải. Retry-After yêu cầu chờ 30 giây, dài hơn deadline còn lại; đánh dấu **BLOCKED_THROTTLED** và báo kết quả chưa hoàn tất.
5. **E:** 1.200 / 2 = **600 giây = 10 phút** để gửi về lý thuyết. 10% của 1.200 là 120 request bổ sung, cần ít nhất **60 giây** ở cùng rate, chưa kể backoff.
6. **F:** Có 70 + 8 = **78 ca** có bằng chứng đánh giá được; tỷ lệ **78/120 = 65%**. Có 42 ca bị chặn hoặc chưa chạy, không được tính là PASS.

**Tiêu chí đạt:** Bài làm nêu đủ timeout/retry/concurrency/rate; phân biệt retry với request đầu, xử lý an toàn POST và 429; có phép tính đúng, tiêu chí dừng, kiểm tra phiên và kết quả coverage có mẫu số minh bạch.

## 14. Checklist trước khi chạy và công bố kết quả

- [ ] Đã xác định host, môi trường, tài khoản, dữ liệu và phương thức được phép.
- [ ] Đã phân loại endpoint chỉ đọc, tác động dữ liệu, stream và job bất đồng bộ.
- [ ] Đã đo baseline và ghi p50/p95/p99 riêng theo nhóm endpoint.
- [ ] Đã phân biệt connection, read/request và job timeout theo công cụ thực tế.
- [ ] Có giới hạn concurrency theo host, account và toàn staging khi cần.
- [ ] Có rate limit độc lập với concurrency; mọi retry và request phụ được tính quota.
- [ ] Chỉ retry phép thử phù hợp, có max attempts, tổng budget, backoff và jitter.
- [ ] Tôn trọng Retry-After; không retry vô hạn với 401/403/429 hoặc lỗi nghiệp vụ.
- [ ] Không tự phát lại POST/PATCH/DELETE sau timeout nếu chưa xác định tác động.
- [ ] Có checkpoint login/role và không tính request sau khi mất session là authenticated.
- [ ] Có tiêu chí giảm tải/dừng khi 429, 5xx, timeout hoặc health suy giảm.
- [ ] Đã xác minh cấu hình ZAP/HTTP client tương ứng với phiên bản đang dùng.
- [ ] Đã kiểm tra request gửi ra thật, không chỉ thông số trên giao diện.
- [ ] Báo PASS/FAIL/BLOCKED/INCONCLUSIVE/NOT_RUN theo ma trận được duyệt.
- [ ] Lưu commit/bản deploy, policy, số lượng request, thời lượng, lỗi và coverage.
- [ ] Che token/cookie, bảo vệ log, không chia sẻ dữ liệu nhạy cảm trong artifact.

## Tổng kết

**Timeout** giới hạn thời gian chờ, **retry** quyết định gửi lại một request, **concurrency** giới hạn số request đang xử lý và **rate** giới hạn tốc độ khởi tạo request. Chúng tương tác nhưng không thay thế nhau: concurrency thấp vẫn có thể tạo RPS cao khi response nhanh; retry không kiểm soát có thể nhân tải; timeout ngắn có thể tạo false negative còn timeout dài không sửa được sự cố quá tải. Với DAST, hãy bắt đầu từ **phạm vi và số liệu baseline được phê duyệt**, điều chỉnh từng tham số, tôn trọng 429/Retry-After, giới hạn thao tác có tác dụng phụ, xác minh session và lưu trạng thái ca chưa hoàn tất. OWASP ZAP cung cấp bằng chứng runtime, Semgrep/CodeQL hỗ trợ hiểu đường mã và tác động; kết quả chỉ đáng tin trong CI/CD khi có **ngân sách lưu lượng, phiên bản, độ bao phủ và hồ sơ triage minh bạch**.
