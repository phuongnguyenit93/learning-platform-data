# Xử lý 408, 429, 5xx và hướng dẫn Retry-After trong HTTP client

Một ứng dụng gọi API đối tác có thể gặp **408 Request Timeout**, **429 Too Many Requests** hoặc **5xx Server Error** dù request và dữ liệu đầu vào hoàn toàn hợp lệ. Đây không phải một nhóm lỗi đồng nhất: **408** gắn với thời gian server chờ request, **429** cho biết giới hạn tốc độ đã bị vượt qua, còn **5xx** phản ánh việc server hoặc tầng trung gian không thể hoàn thành yêu cầu. Một số response có **Retry-After** hướng dẫn client chờ trước khi gửi request tiếp theo.

Trong module **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT**, bài học thuộc chương **Phản hồi và lỗi** này tập trung vào cách thiết kế HTTP client tin cậy khi tích hợp dịch vụ: **phân loại đúng status, quyết định có nên retry, hiểu Retry-After, giới hạn thời gian/tài nguyên, bảo vệ thao tác ghi và quan sát kết quả**. Ví dụ sử dụng **JDK HttpClient**, **Spring RestClient** và **Spring WebClient**, đồng thời liên hệ timeout, connection pool và kiểm thử các tình huống mạng bất thường.

Sau khi học, bạn cần có khả năng:

- Phân biệt **HTTP 408**, **HTTP 429**, **HTTP 500/502/503/504** với timeout ở máy khách hoặc lỗi kết nối không có HTTP response.
- Giải thích vì sao **không phải mọi 5xx đều nên retry** và vì sao method/khả năng lặp lại tác vụ quan trọng hơn riêng status.
- Đọc **Retry-After** theo hai dạng **delay-seconds** và **HTTP-date**, xử lý giá trị quá lớn hoặc không hợp lệ, phối hợp với backoff và deadline.
- Xây retry policy có **giới hạn lần thử, jitter, tổng thời gian, giới hạn đồng thời và quản lý tài nguyên**.
- Lựa chọn cách xử lý response và exception phù hợp với JDK HttpClient, Spring RestClient hoặc WebClient.
- Kiểm thử response lỗi liên tiếp, network timeout, nguy cơ retry storm và idempotency của thao tác ghi.

## 1. HTTP status là một phần của kết quả, không phải mọi lỗi đều có status

Một HTTP request có thể thất bại ở nhiều thời điểm:

~~~mermaid
flowchart TD
    A["Ứng dụng chuẩn bị HTTP request"] --> B["DNS / TCP / TLS / chờ pool"]
    B -->|Thất bại| X["Lỗi transport: có thể chưa có HTTP response"]
    B -->|Thành công| C["Gửi request, đợi server"]
    C -->|Timeout / connection reset| X
    C -->|Có HTTP response| D{"Status"}
    D -->|"2xx"| E["Xử lý body thành công"]
    D -->|"408"| F["Server hết thời gian chờ request"]
    D -->|"429"| G["Request bị giới hạn tốc độ"]
    D -->|"5xx"| H["Server / gateway không hoàn thành request"]
    D -->|"4xx khác"| I["Xử lý lỗi theo hợp đồng API"]
    F --> J["Đánh giá chính sách retry"]
    G --> J
    H --> J
    X --> J
    J --> K{"An toàn để thử lại và còn ngân sách?"}
    K -->|Có| L["Chờ theo backoff / Retry-After rồi thử lại"]
    K -->|Không| M["Trả lỗi hoặc kết quả cuối cho caller"]
    L --> A
~~~

Điểm quan trọng: **HTTP 408 hoặc 504 là response đã nhận được từ một HTTP peer**. Ngược lại, lỗi DNS, TCP, TLS, connection reset hoặc **client-side request timeout** có thể xảy ra mà không nhận bất kỳ status nào. Với các trường hợp không có response, client thường còn **ít thông tin hơn** về việc server có thực sự xử lý request hay chưa.

| Tình huống | Ai phát hiện/trả lỗi? | Có HTTP response? | Nguyên nhân thường gặp |
| --- | --- | --- | --- |
| **408 Request Timeout** | Server/gateway nhận request | Có, status **408** | Server không nhận được request hoàn chỉnh trong thời gian sẵn sàng chờ. |
| **429 Too Many Requests** | Upstream/API gateway/rate limiter | Có, status **429** | Vượt quota, tốc độ hoặc chính sách giới hạn theo token, user, IP, endpoint. |
| **500 Internal Server Error** | Server | Có, status **500** | Lỗi không mong đợi hoặc không phân loại chi tiết ở backend. |
| **502 Bad Gateway** | Gateway/proxy | Có, status **502** | Gateway nhận response không hợp lệ từ upstream. |
| **503 Service Unavailable** | Server/gateway | Có, status **503** | Dịch vụ tạm thời không sẵn sàng, có thể do quá tải hoặc bảo trì. |
| **504 Gateway Timeout** | Gateway/proxy | Có, status **504** | Gateway không nhận phản hồi kịp thời từ upstream. |
| **HttpTimeoutException / ReadTimeoutException** | HTTP client/transport | Thường không | Request hoặc hoạt động mạng vượt timeout cấu hình ở client. |
| **ConnectException / SSLException / UnknownHostException** | Stack mạng/client | Không có response hữu ích | Không thể thiết lập kết nối hoặc bắt tay TLS/phân giải DNS. |

Không đánh đồng **thời gian server trả HTTP 408** với **connect timeout**, **response timeout**, **read timeout** và **deadline tổng** trong client. Mỗi loại cho biết hệ thống đang đợi ở một giai đoạn khác nhau và có tác động khác nhau tới khả năng thử lại.

## 2. Ý nghĩa của 408, 429 và từng nhóm 5xx

### 2.1. HTTP 408 Request Timeout

**408** cho biết server **không nhận được request hoàn chỉnh trong thời gian mà server sẵn sàng đợi**. Theo HTTP semantics, client có thể lặp lại request trên một kết nối mới nếu thích hợp. Server có thể đóng kết nối sau response để tránh tiếp tục đợi dữ liệu từ client cũ.

Các nguyên nhân có thể gặp là upload quá chậm, mạng yếu, một peer gửi thiếu body hoặc timeout tại reverse proxy. Không nên diễn giải 408 đơn giản là “server xử lý nghiệp vụ quá lâu”. Cũng không nên coi 408 là bằng chứng chắc chắn rằng **không có bất kỳ thay đổi nghiệp vụ nào xảy ra** trong hệ thống có nhiều proxy hoặc khi thông tin về request không đầy đủ.

Một **GET** idempotent có thể được cân nhắc retry qua kết nối mới. Với **POST** tạo đơn hàng hay thanh toán, cần kiểm tra hợp đồng nghiệp vụ và idempotency key; trong trường hợp client/connection bị ngắt, không tự kết luận server đã bỏ qua toàn bộ request.

### 2.2. HTTP 429 Too Many Requests

**429** (RFC 6585) diễn đạt việc client đã gửi **quá nhiều request trong một khoảng hoặc phạm vi giới hạn**. Giới hạn có thể tính theo API key, tenant, IP, user, endpoint hoặc toàn dịch vụ. Response có thể cung cấp **Retry-After**.

Ví dụ:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 60

{"type":"https://api.example.com/problems/rate-limit",
 "title":"Rate limit exceeded"}
~~~

Response này yêu cầu client **không thử lại ngay lập tức**. Tự retry ngay với cùng tốc độ có thể khiến quota bị vượt lâu hơn, tăng tải và làm các request hợp lệ khác bị ảnh hưởng. Retry-After gợi ý thời điểm thử lại; nó **không cấp bảo đảm** rằng lần thử tiếp theo sẽ thành công.

Nếu 429 lặp lại thường xuyên, phải xử lý **nguyên nhân phát tải**: rate limiter ở phía client, giới hạn concurrency, batch request, cache, giảm polling hoặc phối hợp quota với đối tác. Retry chỉ là biện pháp phục hồi ở mức từng thao tác.

### 2.3. HTTP 500, 502, 503 và 504

| Status | Diễn giải | Hướng xử lý mặc định có cân nhắc |
| --- | --- | --- |
| **500 Internal Server Error** | Server gặp lỗi không mong đợi. | Có thể tạm thời, cũng có thể là lỗi lập trình/dữ liệu kéo dài. Chỉ retry có giới hạn nếu API contract và quan sát cho thấy hợp lý. |
| **502 Bad Gateway** | Gateway/proxy nhận phản hồi không hợp lệ từ upstream. | Thường là ứng viên retry có giới hạn cho GET/idempotent operations, sau khi xét tải và deadline. |
| **503 Service Unavailable** | Tạm thời không phục vụ do quá tải hoặc bảo trì. | Tôn trọng **Retry-After** khi có; áp backoff, tránh retry storm và phối hợp circuit breaker. |
| **504 Gateway Timeout** | Gateway đợi upstream quá lâu. | Có thể retry tác vụ đọc; với thao tác ghi **không biết upstream đã commit hay chưa**, phải dựa vào idempotency. |
| **501 Not Implemented** | Server không hỗ trợ chức năng được yêu cầu. | Thường **không** retry nguyên request nếu không thay đổi cách gọi. |
| **505 HTTP Version Not Supported** | Server không hỗ trợ phiên bản HTTP được yêu cầu. | Không retry y hệt; cần thay đổi cấu hình giao thức/đường truyền nếu hợp đồng cho phép. |

Không thể chọn chính sách **retry toàn bộ 5xx** chỉ dựa vào chữ số đầu của status. Các mã như **501** hoặc **505** thường mô tả một điều kiện cấu hình/khả năng hỗ trợ không được khắc phục bằng chờ vài trăm mili giây. Ngay cả **500** cũng có thể do dữ liệu đầu vào kích hoạt lỗi lập trình lặp lại, nên retry vô ích.

### 2.4. 504 khác client timeout và khác 408

Ví dụ client gọi qua gateway:

~~~text
Client            Gateway                 Service
   | POST order      |                       |
   |---------------->| POST order            |
   |                 |---------------------->|
   |                 |  Đợi quá lâu           |
   |<--- 504 --------|                       |
   |                                         |
   |                    Service vẫn có thể hoàn thành POST
~~~

**504** không chứng minh service chưa tạo đơn hàng. Tương tự, client tự timeout hoặc nhận connection reset có thể chỉ có nghĩa **client chưa biết kết quả**. Khi thao tác mang tác dụng phụ, ứng dụng nên tra cứu trạng thái bằng **idempotency key / business key / request ID** hoặc cơ chế đối soát thay vì gửi lại vô điều kiện.

## 3. Quyết định retry là kết hợp nhiều điều kiện

Chỉ retry khi **đồng thời** đáp ứng các điều kiện sau:

1. **Lỗi có khả năng tạm thời** và chính sách API cho phép thử lại: ví dụ 429, 503 hoặc một số 502/504/408.
2. **Thao tác có thể lặp lại an toàn**: method idempotent theo giao thức và hành vi thực tế, hoặc endpoint có cơ chế khử trùng lặp rõ ràng.
3. **Nguồn request body có thể phát lại** mà không gửi dữ liệu khác hoặc bỏ mất byte.
4. **Còn ngân sách thời gian** cho thời gian chờ và request kế tiếp.
5. **Còn ngân sách số lần thử, concurrency, rate limit** và hệ thống không ở trạng thái cần dừng gửi tải.
6. **Đích kết nối vẫn đáng tin cậy**, credential, header và URI không bị thay đổi ngoài hợp đồng.

~~~mermaid
flowchart TD
    A["Nhận HTTP response / transport exception"] --> B{"Status hoặc lỗi có thể phục hồi?"}
    B -->|Không| F["Trả kết quả/lỗi cuối"]
    B -->|Có| C{"Thao tác idempotent hoặc có chống xử lý trùng?"}
    C -->|Không| F
    C -->|Có| D{"Có thể replay body? Còn max attempts?"}
    D -->|Không| F
    D -->|Có| E["Tính backoff + Retry-After"]
    E --> G{"Còn deadline và capacity?"}
    G -->|Không| F
    G -->|Có| H["Chờ không gây nghẽn, gửi lần kế"]
~~~

**Retry không phải xử lý lỗi bằng cách biến tất cả lỗi thành thành công.** Khi hết số lần thử hoặc không được retry, client phải **giữ nguyên nguyên nhân** và trả lỗi có ngữ nghĩa tới caller. Không nuốt mất status, request ID, loại timeout hoặc retry count.

## 4. Idempotency: điều kiện quan trọng hơn riêng status

Một thao tác **idempotent** có cùng tác động dự kiến lên trạng thái server nếu thực hiện nhiều lần như khi thực hiện một lần (không có nghĩa mọi response đều giống nhau). Theo HTTP semantics, **GET/HEAD/OPTIONS/TRACE** là các method an toàn (safe); **PUT/DELETE** là idempotent nhưng vẫn có thể thay đổi dữ liệu; **POST/PATCH** thường không bảo đảm idempotent.

| Request | Thường được retry tự động? | Cần kiểm tra |
| --- | --- | --- |
| **GET /products/42** | Có thể, nếu lỗi tạm thời và đủ ngân sách. | Giới hạn tải, token, caching, deadline. |
| **HEAD /files/42** | Có thể. | Cùng nguyên tắc với GET. |
| **PUT /settings/42** với body cố định | Có thể theo ngữ nghĩa HTTP, nhưng cần xem API thực tế. | Body có thể replay; version/concurrency control; tác dụng phụ ngoài dữ liệu chính. |
| **DELETE /items/42** | Có thể về tính idempotent, nhưng không mặc định cho mọi tích hợp. | Response lần 2 có thể 404; kiểm tra hợp đồng và hệ quả bên ngoài. |
| **POST /orders** | Không tự động nếu không có cơ chế an toàn. | Tạo trùng đơn hàng khi request trước đã được xử lý. |
| **POST /payments** | Không tự động nếu chưa xác nhận idempotency của payment API. | Idempotency key, thời hạn hiệu lực, trạng thái kết quả chưa xác định. |
| **PATCH /inventory/42** tăng số lượng thêm 1 | Thường không. | Mỗi lần phát lại có thể cộng thêm 1 đơn vị. |

Ví dụ hệ thống gửi yêu cầu tạo đơn hàng:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: order-CUS7-20261211-001

{"customerId":"CUS-7","amount":100}
~~~

**Idempotency-Key** chỉ giúp chống xử lý trùng khi **upstream có tài liệu và triển khai đúng cơ chế này**. Client phải dùng **cùng key cho mọi lần thử lại của cùng một logical operation**, và không tái sử dụng key giữa hai đơn hàng độc lập. Cần tuân thủ phạm vi key, thời hạn lưu, quy tắc hash body, response khi trùng và khả năng tra cứu trạng thái. Tự thêm một header mà server không hỗ trợ **không làm POST trở thành idempotent**.

Ngay cả với GET, tránh retry nếu nó kích hoạt tác vụ nặng ở backend hoặc nếu hệ thống đang quá tải. Method safe/idempotent là **điều kiện thuận lợi**, không phải giấy phép gửi không giới hạn.

## 5. Header Retry-After: hai dạng hợp lệ

Theo HTTP Semantics, **Retry-After** mang một trong hai kiểu giá trị:

1. **delay-seconds**: số nguyên thập phân không âm, chỉ số giây cần đợi sau khi nhận response.
2. **HTTP-date**: thời điểm cụ thể theo định dạng HTTP date, phổ biến là **IMF-fixdate** với timezone **GMT**.

Ví dụ delay-seconds:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
~~~

Ví dụ HTTP-date (ngày chỉ để minh họa định dạng):

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: Tue, 15 Nov 1994 08:12:31 GMT
~~~

**Retry-After: 120** có nghĩa chờ **ít nhất khoảng 120 giây**, không phải retry 120 lần. Với HTTP-date, client tính khoảng chờ từ thời điểm hiện tại tới mốc được chỉ định. HTTP-date trong quá khứ có thể được xem là thời gian chờ bằng 0, nhưng vẫn nên áp dụng backoff tối thiểu để tránh phát tải tức thì khi server vẫn đang lỗi.

Header này thường gặp ở:

- **503 Service Unavailable**: server nêu khoảng thời gian dự kiến không sẵn sàng.
- **429 Too Many Requests**: endpoint áp dụng rate limit và có thể hướng dẫn lúc thử lại.
- **3xx Redirection**: chuẩn HTTP cũng cho phép dùng Retry-After để gợi ý chờ trước khi theo redirect; tình huống này khác retry lỗi.

Không giả định **mọi 429/503 đều có Retry-After**. Client cần chính sách backoff dự phòng khi header vắng mặt; nếu header sai cú pháp, cần ghi nhận và xử lý thận trọng theo chính sách ứng dụng.

### 5.1. So sánh Retry-After với những header rate-limit khác

Một số API cung cấp thông tin quota bổ sung như **RateLimit-Limit**, **RateLimit-Remaining**, **RateLimit-Reset** (hoặc các tên header riêng của nhà cung cấp). **Không được tự coi các header này là tương đương Retry-After**: định dạng và ý nghĩa có thể khác nhau, ví dụ Reset là thời điểm, số giây hoặc giá trị theo một tiêu chuẩn cụ thể.

Khi đối tác có cả Retry-After và thông tin reset quota, hãy tuân thủ hợp đồng của họ; không tự biến mọi con số thành khoảng chờ tính bằng giây. Mọi quyết định có thể cần phân biệt **rate limit theo tenant/token** và hạn mức toàn hệ thống.

### 5.2. Clock skew, số quá lớn và dữ liệu không hợp lệ

Với dạng HTTP-date, đồng hồ của client và server có thể lệch nhau. HTTP **Date** trên response có thể hỗ trợ đánh giá chênh lệch thời gian khi triển khai thuật toán điều chỉnh, nhưng cần xử lý cẩn thận thời gian truyền, giá trị thiếu và đồng hồ không đáng tin. Với khoảng chờ đã tính, nên dùng **đồng hồ đơn điệu** để quản lý deadline thực thi.

Các trường hợp cần xét:

| Header | Diễn giải / chính sách |
| --- | --- |
| **Retry-After: 30** | Chờ ít nhất 30 giây nếu còn deadline; nếu không, dừng retry hoặc chuyển sang lịch xử lý khác. |
| **Retry-After: 0** | Server không yêu cầu đợi thêm; vẫn có thể áp backoff nhỏ và giới hạn tải. |
| **Retry-After: -1** | Không phải delay-seconds hợp lệ. Không coi là -1 giây rồi retry ngay. |
| **Retry-After: 1.5** | Không hợp lệ với delay-seconds; không ép sang 1.5 giây tùy tiện. |
| **Retry-After: never** | Không hợp lệ. Phân loại header lỗi; dùng policy dự phòng hoặc dừng retry. |
| **Retry-After: 9999999999999999999** | Giá trị rất lớn có thể overflow kiểu số. Không biến overflow thành 0 rồi retry ngay. |
| HTTP-date đã qua | Độ trễ gợi ý bằng 0; có thể áp backoff tối thiểu. |
| HTTP-date ở quá xa tương lai | Không ngủ hàng ngày trong một request đồng bộ; đánh giá deadline hoặc đưa tác vụ vào hàng đợi trì hoãn có kiểm soát. |
| Nhiều header Retry-After mâu thuẫn | Không chọn ngẫu nhiên giá trị nhỏ nhất; có thể từ chối tự retry và báo lỗi giao thức. |

## 6. Tính thời gian chờ: backoff, jitter và Retry-After

**Exponential backoff** tăng khoảng chờ giữa các lần thử để tránh tạo tải dồn. Một chính sách điển hình:

~~~text
baseBackoff = 200 ms
cap         = 3 s
maxAttempts = 3   (1 lần đầu + tối đa 2 lần retry)

Trần backoff theo số lần retry:
retry 1: 200 ms
retry 2: 400 ms
retry 3: 800 ms
... tới tối đa 3 s
~~~

**Jitter** thêm yếu tố ngẫu nhiên để nhiều client gặp lỗi cùng lúc không cùng retry ở một thời điểm. Với **full jitter**, lấy ngẫu nhiên khoảng chờ từ **0** tới trần backoff của lần retry đó. Trong môi trường cần tránh retry tức thì, có thể áp một **sàn chờ tối thiểu**.

Khi response có Retry-After hợp lệ và policy quyết định được retry, cách phối hợp đơn giản:

\[
\text{delay} = \max(\text{local backoff with jitter},\ \text{Retry-After delay})
\]

Nếu **Retry-After** dài hơn thời gian còn lại của logical request, **không rút ngắn Retry-After chỉ để thử lại sớm**. Hãy dừng retry, trả 429/503 phù hợp hoặc lên lịch thực hiện lại ở tầng job nếu nghiệp vụ cho phép. Thời gian chờ là một **gợi ý về thời điểm được thử**, không phải cam kết server sẽ phục hồi.

Ví dụ:

| Retry | Jitter/backoff nội bộ | Retry-After | Quyết định |
| --- | --- | --- | --- |
| 1 | 150 ms | Không có | Đợi 150 ms nếu còn deadline. |
| 1 | 150 ms | 2 s | Đợi ít nhất 2 s. |
| 2 | 350 ms | 0 s | Đợi 350 ms để phân tán tải. |
| 2 | 350 ms | 1 giờ | Nếu deadline chỉ còn 3 giây, không gửi lại trong logical request hiện tại. |

**Giới hạn số lần thử** cần dùng cùng **deadline tổng**. Ba lần thử, mỗi lần timeout 5 giây cộng khoảng backoff có thể tiêu thụ gần 15 giây hoặc hơn. Một caller có deadline 6 giây phải phân bổ lại timeout cho từng lần và dừng khi hết thời gian. Chỉ giới hạn số retry chưa đủ.

### 6.1. Retry storm và tải khuếch đại

Nếu một dịch vụ đang quá tải và **100 client** cùng retry mỗi request **3 lần**, nó có thể nhận tới **300 lượt request** thay vì 100, làm sự cố nặng thêm. Với chuỗi nhiều microservice, retry ở nhiều tầng cùng lúc còn nhân số lượt request lên nhiều lần.

Các cơ chế bổ trợ:

- **Client-side rate limiting** hoặc token bucket theo upstream/API key.
- **Concurrency limit / bulkhead** để giới hạn request đang bay và hàng đợi.
- **Circuit breaker** để giảm gọi khi upstream đang lỗi trên diện rộng.
- **Retry budget** theo tỉ lệ lưu lượng, tránh retry chiếm hết tài nguyên của request mới.
- **Caching/batching** với thao tác đọc phù hợp, tránh gọi lại cùng dữ liệu.
- **Coordinated throttling** khi có nhiều instance cùng dùng một API key/quota; chờ tại từng instance độc lập không luôn giải quyết quota chia sẻ.

Không dùng **Thread.sleep** trên Reactor Netty event loop hoặc các thread xử lý bất đồng bộ nhạy cảm độ trễ. Với WebClient, dùng tín hiệu trì hoãn như **Mono.delay**; với client đồng bộ, chỉ ngủ trên luồng được thiết kế chấp nhận blocking và giữ số request chờ trong giới hạn.

## 7. Java: đọc và kiểm tra Retry-After

JDK **HttpClient** trả **HttpResponse** cho cả các HTTP status lỗi, chẳng hạn 408, 429 hoặc 503. HTTP 4xx/5xx **không tự động làm HttpClient.send ném exception**. Phải kiểm tra status:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

HttpClient client = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(2))
        .build();

HttpRequest request = HttpRequest.newBuilder(
                URI.create("https://api.example.com/v1/products/42"))
        .timeout(Duration.ofSeconds(4))
        .GET()
        .build();

HttpResponse<Void> response = client.send(
        request, HttpResponse.BodyHandlers.discarding());

int status = response.statusCode();
String retryAfter = response.headers()
        .firstValue("Retry-After")
        .orElse(null);

System.out.printf("status=%d, hasRetryAfter=%b%n",
        status, retryAfter != null);
~~~

**BodyHandlers.discarding()** phù hợp khi chỉ cần status/header, không muốn giữ toàn bộ error body trong RAM. Với hệ thống cần nội dung lỗi có cấu trúc, đọc **body có giới hạn kích thước**, tránh log thông tin nhạy cảm. Endpoint trong ví dụ là địa chỉ minh họa.

### 7.1. Parser cho delay-seconds và HTTP-date

Ví dụ dưới đây nhận một giá trị Retry-After và thời điểm nhận response. Nó trả **Optional.empty()** cho header không hợp lệ; với giá trị quá xa, nó giữ một **giới hạn an toàn lớn** để caller nhận ra phải **dừng retry trong request có deadline ngắn**, thay vì để overflow thành zero.

~~~java
import java.math.BigInteger;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.util.Optional;

public final class RetryAfterParser {
    private static final Duration FAR_FUTURE = Duration.ofDays(365);

    private RetryAfterParser() {}

    public static Optional<Duration> parse(String raw, Instant now) {
        if (raw == null || raw.isBlank()) {
            return Optional.empty();
        }

        String value = raw.trim();

        // delay-seconds: chỉ nhận chữ số thập phân không âm.
        if (value.matches("[0-9]+")) {
            BigInteger seconds = new BigInteger(value);
            BigInteger maxSeconds =
                    BigInteger.valueOf(FAR_FUTURE.getSeconds());
            if (seconds.compareTo(maxSeconds) > 0) {
                return Optional.of(FAR_FUTURE);
            }
            return Optional.of(Duration.ofSeconds(seconds.longValueExact()));
        }

        // Hỗ trợ định dạng HTTP-date phổ biến (IMF-fixdate).
        try {
            Instant target = ZonedDateTime.parse(
                    value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant();
            if (!target.isAfter(now)) {
                return Optional.of(Duration.ZERO);
            }
            Duration wait = Duration.between(now, target);
            return Optional.of(wait.compareTo(FAR_FUTURE) > 0
                    ? FAR_FUTURE : wait);
        } catch (DateTimeParseException ex) {
            return Optional.empty();
        }
    }
}
~~~

Đoạn parser minh họa hai dạng cơ bản và có kiểm soát overflow; **không phải implementation đầy đủ mọi biến thể HTTP-date lịch sử** mà một HTTP recipient có thể gặp. Trong production, có thể dùng thư viện date parser đã được kiểm chứng, xử lý header trùng lặp và đưa chính sách clock skew vào phần tích hợp. **FAR_FUTURE không phải lệnh “chỉ chờ tối đa 365 ngày rồi retry”**; với deadline thực tế vài giây/phút, giá trị lớn này khiến caller dừng retry.

Ví dụ kiểm tra:

~~~java
Instant now = Instant.parse("2026-12-11T02:00:00Z");

System.out.println(RetryAfterParser.parse("90", now));
// Optional[PT1M30S]

System.out.println(RetryAfterParser.parse(
        "Fri, 11 Dec 2026 02:01:00 GMT", now));
// Optional[PT1M]

System.out.println(RetryAfterParser.parse("-2", now));
// Optional.empty
~~~

### 7.2. Một vòng retry GET có giới hạn trong JDK HttpClient

Ví dụ sau cố ý **chỉ retry GET** và các status được chọn: **408, 429, 502, 503, 504**. Nó không retry **500** mặc định, không replay body và không xử lý retry ngoại lệ transport (cần chính sách riêng). **maxAttempts = 3** là tổng số request, bao gồm lần đầu.

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.net.http.HttpTimeoutException;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

public final class BoundedGetGateway {
    private static final int MAX_ATTEMPTS = 3;
    private static final Duration TOTAL_DEADLINE = Duration.ofSeconds(8);

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public HttpResponse<String> get(URI target)
            throws IOException, InterruptedException {

        long deadline = System.nanoTime() + TOTAL_DEADLINE.toNanos();

        for (int attempt = 1; attempt <= MAX_ATTEMPTS; attempt++) {
            long remaining = deadline - System.nanoTime();
            if (remaining <= 0) {
                throw new HttpTimeoutException("Overall HTTP deadline exceeded");
            }

            HttpRequest request = HttpRequest.newBuilder(target)
                    .timeout(Duration.ofNanos(remaining))
                    .GET()
                    .build();

            HttpResponse<String> response =
                    client.send(request, HttpResponse.BodyHandlers.ofString());

            int status = response.statusCode();
            if (!retryableStatus(status) || attempt == MAX_ATTEMPTS) {
                return response;
            }

            List<String> hints =
                    response.headers().allValues("Retry-After");
            if (hints.size() > 1) {
                return response; // Không retry khi hint mơ hồ.
            }

            // Full jitter với trần 200 ms sau lần đầu, 400 ms lần kế.
            long ceilingMillis = 200L << (attempt - 1);
            Duration localBackoff = Duration.ofMillis(
                    ThreadLocalRandom.current()
                            .nextLong(ceilingMillis + 1));

            Duration hinted = hints.isEmpty()
                    ? Duration.ZERO
                    : RetryAfterParser.parse(hints.get(0), Instant.now())
                            .orElse(Duration.ZERO);

            Duration delay = hinted.compareTo(localBackoff) > 0
                    ? hinted : localBackoff;

            long available = deadline - System.nanoTime();
            if (available <= 0 || delay.toNanos() >= available) {
                return response; // Chưa đủ thời gian để chờ và thử lại.
            }
            TimeUnit.NANOSECONDS.sleep(delay.toNanos());
        }
        throw new IllegalStateException("Unreachable");
    }

    private static boolean retryableStatus(int status) {
        return status == 408 || status == 429 || status == 502
                || status == 503 || status == 504;
    }
}
~~~

Ở đây, **RetryAfterParser** là class ở phần trước. Code là ví dụ về **status-based retry cho một GET có thể lặp lại**; với status lỗi sau khi hết ngân sách, nó **trả HttpResponse cuối** để tầng gọi phân loại và ánh xạ lỗi. Đối với client thực tế:

- Nếu header Retry-After **không parse được**, ví dụ chọn backoff nội bộ; chính sách chặt hơn có thể chọn **không retry**. Cần log loại lỗi header đã được làm sạch.
- **BodyHandlers.ofString()** gom toàn bộ response body vào RAM; thay bằng handler phù hợp và giới hạn body nếu upstream không đáng tin hoặc payload lớn.
- Exception như **HttpTimeoutException**, **ConnectException** hoặc **IOException** hiện được **truyền ra ngay**; muốn retry loại lỗi đó phải bổ sung nhánh riêng dựa trên idempotency và khả năng đã gửi request. Không coi mọi IOException đều có thể thử lại.
- Ví dụ dùng **Thread.sleep** gián tiếp qua TimeUnit chỉ trong luồng đồng bộ được phép blocking. Không đưa vòng này chạy trên Reactor event loop.
- Để code production hoàn thiện hơn, cần policy rate limit/circuit breaker, phân loại HTTP-date thiếu chuẩn, xử lý cancelled/interrupted task, inject Clock và Delay để kiểm thử tất định, quan sát từng attempt, đồng thời bảo đảm target/redirect đã được kiểm tra theo chính sách upstream.

## 8. Spring RestClient: phân biệt response exception và transport exception

Với **Spring RestClient**, lời gọi **retrieve()** thường biến HTTP 4xx/5xx thành một exception phản ánh status. Trong Spring, **RestClientResponseException** cung cấp status, headers và error body:

~~~java
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientResponseException;

RestClient restClient = RestClient.builder()
        .baseUrl("https://api.example.com")
        .build();

try {
    Product product = restClient.get()
            .uri("/v1/products/{id}", "42")
            .retrieve()
            .body(Product.class);
    use(product);
} catch (RestClientResponseException ex) {
    int status = ex.getStatusCode().value();
    String retryAfter = ex.getResponseHeaders() == null
            ? null
            : ex.getResponseHeaders().getFirst("Retry-After");

    // Chuyển sang error model của tầng tích hợp; quyết định retry
    // nằm trong policy có giới hạn và biết method/idempotency.
    throw mapUpstreamError(status, retryAfter, ex);
}
~~~

Trong ví dụ, **Product**, **use** và **mapUpstreamError** thuộc code nghiệp vụ và cần định nghĩa theo ứng dụng. Mục tiêu là biểu diễn cách lấy **status và Retry-After**. Với lỗi không có response như connection timeout/DNS/TLS, Spring thường dùng các exception request/transport (ví dụ **ResourceAccessException**) nên có **nhánh phân loại riêng**; không cố ép mọi ngoại lệ thành mã 503.

Hai lưu ý quan trọng:

1. **Không retry bằng cách bắt Exception chung** quanh mọi RestClient call. Điều đó có thể retry JSON decode error, lỗi validation, 401/403, 400 hoặc lỗi lập trình không thể phục hồi.
2. Timeout, pooling và khả năng retry request body phụ thuộc **ClientHttpRequestFactory**/transport đã cấu hình. Một interceptor retry ở tầng trên phải biết mình đang lặp lại thao tác nào và response/body có đã được giải phóng chưa.

Nếu cần quan sát status/header trung gian mà **không kích hoạt cách xử lý status mặc định của retrieve()**, RestClient hỗ trợ **exchange(...)**:

~~~java
record UpstreamStatus(int code, String retryAfter) {}

UpstreamStatus result = restClient.get()
        .uri("/v1/health")
        .exchange((request, response) -> new UpstreamStatus(
                response.getStatusCode().value(),
                response.getHeaders().getFirst("Retry-After")));
~~~

**exchange** cho phép tự xử lý response, nhưng gateway phải quản lý body/đóng tài nguyên đúng cách nếu cần đọc dữ liệu. Không nên dùng **exchange** chỉ để bỏ qua status lỗi và trả 200 từ API của mình.

## 9. Spring WebClient: retry không chặn event loop

**Spring WebClient** dùng **Mono/Flux**; với **retrieve()**, HTTP 4xx/5xx thường tạo **WebClientResponseException** chứa status, headers và thông tin response. Sự khác biệt lớn với RestClient là **thời gian chờ retry phải được mô tả bằng tín hiệu reactive**, không dùng **Thread.sleep** trên event loop.

Ví dụ xử lý status và lấy Retry-After:

~~~java
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;

WebClient webClient = WebClient.builder()
        .baseUrl("https://api.example.com")
        .build();

Mono<String> result = webClient.get()
        .uri("/v1/products/{id}", "42")
        .retrieve()
        .bodyToMono(String.class)
        .onErrorMap(WebClientResponseException.class, ex -> {
            int status = ex.getStatusCode().value();
            String hint = ex.getHeaders().getFirst("Retry-After");
            return new UpstreamException(status, hint, ex);
        });
~~~

**UpstreamException** là kiểu exception nghiệp vụ do ứng dụng định nghĩa; đoạn này minh họa phân loại lỗi, **chưa tự retry**. Nếu client gọi **block()** trên luồng không phù hợp hoặc đặt **Thread.sleep** vào callback, event loop có thể bị nghẽn, làm hỏng đặc tính non-blocking của pipeline.

### 9.1. RetryWhen chỉ theo status đã chọn

Đối với một GET idempotent, có thể dùng **retryWhen** với Reactor. Ví dụ dưới đây giới hạn tổng cộng **3 lần gọi** và tối đa **8 giây** cho pipeline; nó kiểm tra Retry-After, kết hợp backoff và trì hoãn qua **Mono.delay**:

~~~java
import java.time.Duration;
import java.time.Instant;
import org.springframework.web.reactive.function.client.WebClientResponseException;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Retry retryForGet = Retry.from(signals ->
        signals.concatMap(signal -> {
            Throwable error = signal.failure();
            if (signal.totalRetries() >= 2
                    || !(error instanceof WebClientResponseException ex)
                    || !retryableStatus(ex.getStatusCode().value())) {
                return Mono.error(error);
            }

            long ceilingMs = 200L << (int) signal.totalRetries();
            Duration local = Duration.ofMillis(ceilingMs);
            String raw = ex.getHeaders().getFirst("Retry-After");

            Duration hinted = RetryAfterParser
                    .parse(raw, Instant.now())
                    .orElse(Duration.ZERO);
            Duration delay = hinted.compareTo(local) > 0
                    ? hinted : local;

            // Nếu hint quá dài, đẩy lỗi ra để caller quyết định lên lịch sau.
            if (delay.compareTo(Duration.ofSeconds(5)) > 0) {
                return Mono.error(error);
            }
            return Mono.delay(delay);
        }));

Mono<String> response = webClient.get()
        .uri("/v1/products/{id}", "42")
        .retrieve()
        .bodyToMono(String.class)
        .retryWhen(retryForGet)
        .timeout(Duration.ofSeconds(8));
~~~

Trong đoạn này, **retryableStatus** là hàm phân loại như ví dụ JDK ở phần 7, và **RetryAfterParser** là helper ở phần 7.1. Các phần tử **Mono.delay** được phát sau một khoảng đợi mà không dùng Thread.sleep. Vì **retryWhen** lặp lại việc subscribe, một WebClient request Publisher thông thường sẽ phát request mới ở mỗi attempt.

Đây là ví dụ **giới hạn cơ bản**, không phải mẫu hoàn chỉnh cho mọi sản phẩm. Để đưa vào production:

- Thêm **jitter** trong cách tính local delay, tránh nhiều instance cùng gọi lại ở một thời điểm.
- Dùng **deadline tổng** và giới hạn theo upstream thực sự, kết hợp concurrency/rate budget; **timeout** sau retryWhen ở đây áp dụng cho toàn chuỗi Publisher.
- Xử lý riêng **WebClientRequestException**/lỗi kết nối không có response nếu contract cho phép; **không** mặc định retry mọi exception.
- Nếu response lỗi có body lớn, cấu hình giới hạn codec và phân loại lỗi mà không buffer vô hạn.
- Nếu là POST hoặc request body streaming, cần xác nhận dữ liệu phát lại được và có idempotency; chỉ copy ví dụ GET cho thao tác ghi là không an toàn.
- Một số trường hợp WebClient **onStatus** được tùy biến có thể thay đổi loại exception; policy phải hiểu đúng error model ứng dụng.

### 9.2. Vì sao không chỉ viết retryWhen(Retry.max(3))?

**Retry.max(3)** có thể retry **mọi lỗi** trong pipeline, bao gồm cả 400, 401, lỗi decode JSON, timeout không rõ trạng thái commit hoặc lỗi nghiệp vụ, nếu không có filter. Nó cũng không tự phân tích **Retry-After**, không đặt concurrency limit và không phân biệt thao tác ghi với đọc.

Luôn có bước **filter theo loại lỗi và status**, số lần retry tối đa, backoff/jitter, deadline và observability. Nếu policy cần áp dụng chung ở nhiều client, đóng gói thành một thành phần **RetryPolicy** có kiểm thử, tránh mỗi endpoint tự tạo các quy tắc khác nhau.

## 10. Header và body lỗi: đọc đủ để chẩn đoán, giới hạn để an toàn

Upstream có thể trả:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 30
X-Request-Id: req-52f1

{"type":"https://api.example.com/problems/maintenance",
 "title":"Temporarily unavailable"}
~~~

Client có thể cần **status**, **Retry-After**, **X-Request-Id** và một phần thông tin lỗi để chẩn đoán. Nhưng error body vẫn là dữ liệu do upstream cung cấp; không nên:

- Log toàn bộ body nếu có thể chứa token, PII hoặc nội dung khách hàng.
- Tin rằng mọi 503 đều trả JSON hợp lệ; gateway có thể trả HTML hoặc plain text.
- Giả định response body luôn tồn tại; một số lỗi không có body.
- Buffer không giới hạn body lỗi trong RAM hoặc chuyển thẳng thông báo lỗi upstream cho người dùng cuối.
- Dùng thông điệp lỗi do server phát để quyết định retry thay cho status và policy đã được định nghĩa.

Nên chuẩn hóa một **error model** ở tầng tích hợp, ví dụ:

~~~text
UpstreamCallFailure
  - upstreamService: "catalog"
  - method: "GET"
  - routeTemplate: "/v1/products/{id}"
  - status: 503 (hoặc absent nếu không có response)
  - failureKind: "http_503" | "connect_timeout" | "read_timeout" | ...
  - retryableByPolicy: true/false
  - retryAfter: Duration? (khi parse hợp lệ)
  - attempts: 2
  - elapsed: 1450 ms
  - upstreamRequestId: "...", nếu có
~~~

Điểm then chốt là phân biệt **có HTTP response** hay **không có response**; điều này giúp hỗ trợ đúng 408/429/5xx, đặt retry và điều tra sự cố.

## 11. Timeout, pool, retry và Retry-After phải cùng chia sẻ ngân sách

Giả sử caller cho phép tối đa **6 giây** cho một logical request:

~~~text
0.0 s   Attempt 1: GET   -> 503 sau 0.8 s
0.8 s   Retry-After: 2
2.8 s   Attempt 2: GET   -> 200 sau 1.0 s
3.8 s   Hoàn tất trong deadline 6 s
~~~

Nhưng nếu Retry-After là 60 giây, không thể vừa **tôn trọng hướng dẫn server** vừa hoàn thành retry trong deadline 6 giây. Khi đó:

1. Kết thúc logical request với trạng thái lỗi/response phù hợp.
2. Nếu nghiệp vụ có cơ chế job và được phép xử lý sau, ghi lịch **deferred retry** riêng với khả năng deduplicate/idempotency.
3. Không để một luồng hoặc request HTTP treo tới 60 giây trong khi caller đã hết deadline.

Một HTTP client đáng tin cậy cần xác định:

| Loại ngân sách | Vai trò |
| --- | --- |
| **Connect timeout** | Giới hạn thời gian thiết lập kết nối; tùy library có thể không bao phủ DNS toàn bộ. |
| **Response/read timeout** | Giới hạn các giai đoạn chờ nhận dữ liệu; không thay thế deadline tổng. |
| **Per-attempt timeout** | Thời gian tối đa cho một lần gửi request. |
| **Overall deadline** | Bao phủ nhiều attempt, thời gian backoff, và các bước do caller kiểm soát. |
| **Max attempts** | Giới hạn tổng số request sinh ra bởi một logical operation. |
| **Connection pool/concurrency limit** | Ngăn request retry chiếm cạn connection hoặc hàng đợi. |
| **Retry budget/rate limit** | Giới hạn tổng lưu lượng retry khi nhiều instance cùng lỗi. |

Với HTTP/1.1 hoặc HTTP/2, connection pool và số stream đồng thời có thể là nút thắt. Retry dồn vào pool đang cạn sẽ tăng thời gian chờ trước request, khiến thêm timeout và retry. Chỉ tăng max connections hoặc số thread mà không kiểm soát upstream rate limit có thể khiến tình hình xấu hơn.

## 12. Phân biệt retry, circuit breaker và deferred retry

| Cơ chế | Mục tiêu | Khi phù hợp |
| --- | --- | --- |
| **Retry ngắn trong request** | Hồi phục lỗi thoáng qua ngay khi caller còn đợi. | GET gặp 502, hoặc 503 có Retry-After ngắn và đủ deadline. |
| **Rate limiter** | Giữ tốc độ gửi trong quota. | 429 thường xuyên theo API key/tenant. |
| **Circuit breaker** | Tạm giảm request tới upstream có tỷ lệ lỗi cao. | 503/timeout kéo dài, cần bảo vệ hệ thống gọi. |
| **Bulkhead/concurrency limit** | Ngăn một upstream tiêu thụ toàn bộ tài nguyên. | Nhiều request đang chờ/timeout. |
| **Deferred retry qua queue/job** | Thử lại ở thời điểm xa hơn caller, có lưu trạng thái. | Retry-After dài, bảo trì, batch/sync không cần trả ngay. |
| **Status reconciliation** | Kiểm tra kết quả tác vụ có thể đã commit. | POST payment/order timeout hoặc 504 không rõ kết quả. |

**Deferred retry** cần cơ chế lưu yêu cầu, thời điểm thử, số lần thử, xử lý lỗi vĩnh viễn, dead-letter queue và chống trùng. Không đơn giản đặt một timer trong tiến trình rồi coi việc sẽ chắc chắn chạy lại sau khi ứng dụng restart.

**Circuit breaker** và **Retry-After** có thể phối hợp nhưng không thay thế lẫn nhau: Retry-After là tín hiệu từ một response; breaker dựa trên trạng thái lỗi quan sát được trong một khoảng và giới hạn phát tải từ client.

## 13. Kiểm thử 408, 429, 5xx và Retry-After

Nên dùng **WireMock**, **MockWebServer** hoặc server giả lập có thể điều khiển status, headers, thứ tự response, ngắt kết nối và độ trễ. Đối với retry, test phải đo cả **số request thực nhận** để phát hiện lặp không chủ đích, không chỉ kiểm tra giá trị trả về cuối.

### 13.1. Ma trận hành vi

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| **GET**: 503 rồi 200 | Có một lần retry trong ngân sách; caller nhận 200; ghi lại 2 attempts. |
| **GET**: 429 + Retry-After: 2, sau đó 200 | Không gửi attempt tiếp theo trước thời gian chờ tối thiểu, nếu còn deadline. |
| **GET**: 429 + Retry-After: 600, deadline 5 s | Không thử lại sớm; trả 429 hoặc lỗi tương ứng. |
| **GET**: 429 không có Retry-After | Dùng local backoff + jitter, giới hạn attempts. |
| **GET**: 503 + HTTP-date hợp lệ | Tính đúng thời gian chờ, xét sai lệch đồng hồ. |
| **GET**: 503 + HTTP-date đã qua | Không chờ âm, vẫn áp local backoff nếu policy yêu cầu. |
| **GET**: 503 + số Retry-After cực lớn | Không overflow, không retry tức thì do lỗi parse. |
| **GET**: 502, 503, 504 liên tiếp | Dừng đúng max attempts/deadline, không gửi vô hạn. |
| **GET**: 500 liên tiếp | Theo policy mặc định ví dụ, không retry trừ khi được bật có lý do. |
| **GET**: 501 hoặc 505 | Không retry y hệt request. |
| **GET**: 408 + connection close | Nếu retry, tạo lại request an toàn; client có thể dùng kết nối mới. |
| **GET**: 400/401/403/404 | Không retry vì các status đó không thuộc policy. |
| **POST /orders**: 504 sau khi server đã commit | Không tạo trùng đơn; xác minh idempotency/reconciliation. |
| **POST** body không replay được: 503 | Không phát lại body tùy tiện. |
| Client connect/read timeout, không có status | Phân loại transport failure riêng; không gán 408/504 giả. |
| 100 client cùng nhận 429 | Jitter/rate limiter hạn chế đợt retry đồng loạt. |
| Request bị hủy khi đang chờ retry | Hủy timer/subscription, không gửi attempt tiếp theo. |

### 13.2. Kiểm thử parser Retry-After

Với parser ở phần 7.1, có thể dùng đồng hồ cố định:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;
import java.time.Duration;
import java.time.Instant;
import org.junit.jupiter.api.Test;

class RetryAfterParserTest {
    private static final Instant NOW =
            Instant.parse("2026-12-11T02:00:00Z");

    @Test
    void parsesDelaySeconds() {
        assertEquals(Duration.ofSeconds(90),
                RetryAfterParser.parse("90", NOW).orElseThrow());
    }

    @Test
    void parsesHttpDate() {
        assertEquals(Duration.ofSeconds(60),
                RetryAfterParser.parse(
                        "Fri, 11 Dec 2026 02:01:00 GMT", NOW).orElseThrow());
    }

    @Test
    void rejectsInvalidHint() {
        assertTrue(RetryAfterParser.parse("-5", NOW).isEmpty());
        assertTrue(RetryAfterParser.parse("1.5", NOW).isEmpty());
    }
}
~~~

Các test này không cần chờ thật. Với logic retry, nên inject **Clock**, nguồn tạo jitter và scheduler/Delay abstraction để kiểm tra chính xác khi nào attempt tiếp theo được lên lịch. Reactor hỗ trợ **virtual time** trong kiểm thử reactive; tránh test kéo dài nhiều giây chỉ để xác nhận một khoảng delay.

### 13.3. Kiểm thử network failure và lỗi không có HTTP response

Một server giả lập có thể:

1. Chấp nhận TCP connection rồi **không trả response** đến khi request timeout.
2. Đóng kết nối giữa chừng khi đang đọc request body.
3. Trả header 200 nhưng **ngắt body** trước khi đủ nội dung.
4. Trả 504 từ gateway giả lập trong khi mô phỏng upstream tiếp tục xử lý.
5. Trả 429 liên tiếp từ cùng quota; ghi nhận tổng attempt và độ trễ.

Kiểm thử phải xác minh **lỗi nào có HTTP status**, lỗi nào chỉ là exception transport; không nên viết mã giả “timeout == 408” khi thực tế HTTP client chưa từng nhận 408.

Đối với POST không idempotent, test đếm số tác dụng phụ ở server. Nếu một response bị mất sau khi server đã ghi dữ liệu, client không được tạo hai đơn hàng hoặc hai giao dịch thanh toán do retry thiếu cơ chế chống trùng.

## 14. Quan sát và vận hành

Với tích hợp nhiều upstream, cần quan sát **logical request** và **từng attempt**:

| Tín hiệu | Tác dụng |
| --- | --- |
| **Status cuối và status từng attempt** | Phân biệt 429 thoáng qua với 503 kéo dài, đo recovery sau retry. |
| **Attempt count / retry count** | Phát hiện lưu lượng khuếch đại và retry không cần thiết. |
| **Retry reason** | Ví dụ **http_429**, **http_503**, **connect_timeout**, **connection_reset**. |
| **Retry-After delay và applied wait** | Kiểm tra client có tôn trọng hint hay không. |
| **Overall latency và per-attempt latency** | Tách thời gian upstream, pool, backoff, serialize/deserialize. |
| **Deadline exceeded / retries exhausted** | Biết vì sao client dừng. |
| **Circuit breaker / rate limiter state** | Phát hiện nguồn tải và ngăn retry storm. |
| **Upstream request ID / trace ID** | Đối chiếu log hai phía khi kết quả không rõ ràng. |

Metric labels nên dùng **tên upstream**, **method**, **route template** và nhóm status (408, 429, 5xx) thay vì URL chứa ID động hoặc giá trị token. Không log **Authorization**, Cookie, API key, body nhạy cảm hay query có credential. Nếu cần lưu **Retry-After** gốc để chẩn đoán, cần giới hạn độ dài và tránh log trực tiếp header không tin cậy vào hệ thống không hỗ trợ escaping.

Một dashboard hữu ích có thể hiển thị tỉ lệ 429 theo upstream và API key đã được **ẩn danh/nhóm**, tỉ lệ request có retry, số attempt trung bình, độ trễ P95/P99 **bao gồm retry**, số request bị cắt vì deadline và tình trạng queue/pool.

Khi 429 tăng, ưu tiên kiểm tra **mức phát tải, phân bổ quota và lịch gọi**. Khi 503 tăng, kiểm tra **sức khỏe upstream và cơ chế giảm tải**. Khi 408/504 tăng, kiểm tra **network latency, timeout giữa các hop, body upload và request bị xử lý lâu**. Việc chỉ tăng retry count thường che triệu chứng và tăng tổng tải.

## 15. Bài tập tình huống: đồng bộ tồn kho và tạo đơn hàng

Ứng dụng bán hàng dùng hai endpoint của đối tác:

~~~text
GET  /v1/stock/{sku}      -> đọc tồn kho
POST /v1/orders           -> tạo đơn hàng
~~~

Trong 15 phút, đối tác có các tình huống:

- **GET /v1/stock/SKU-7** đôi khi trả **503 Retry-After: 2**, sau đó thành công.
- Một nhóm GET khác bị **429 Retry-After: 30** vì vượt quota API key.
- **POST /v1/orders** trả **504** dù server thực tế có thể đã ghi đơn hàng.

Một thiết kế phù hợp:

**Với GET tồn kho:** kiểm soát số request đồng thời theo upstream, có thể retry 502/503/504/408 theo policy đọc, dùng backoff+jitter và tôn trọng Retry-After. Nếu quota chung bị 429, giảm tần suất hoặc phối hợp rate limiter giữa các instance. Nếu 30 giây vượt deadline caller, trả kết quả chưa có dữ liệu và hẹn đồng bộ lại bằng cơ chế job phù hợp.

**Với POST tạo đơn hàng:** gửi cùng một **idempotency key** cho cùng logical order nếu đối tác hỗ trợ. Khi gặp 504 hoặc client timeout, ưu tiên tra cứu trạng thái theo order ID/key; không phát lại POST vô điều kiện. Nếu phía đối tác chứng minh idempotency và quy tắc replay rõ ràng, mới retry có giới hạn.

**Với cả hai:** đo status cuối, số attempts, thời gian đợi, request ID, deadline và số byte body; không nhầm HTTP 504 với lỗi timeout tại client, không chuyển token/credential sang host khác do redirect tự động. Cấu hình timeout và connection pool phải phù hợp với tổng concurrency.

## 16. Checklist cho HTTP client tin cậy

1. **Phân loại lỗi đúng:** có response 408/429/5xx hay không có response vì DNS/TCP/TLS/client timeout?
2. **Chỉ retry status phù hợp:** không tự retry tất cả 5xx; 501/505 thường là lỗi cấu hình/khả năng hỗ trợ.
3. **Đánh giá idempotency và body replay:** đặc biệt với POST, PATCH, payment/order và request đã có thể được xử lý.
4. **Đọc Retry-After khi có:** hỗ trợ delay-seconds và HTTP-date, tránh overflow, header trùng/không hợp lệ.
5. **Tôn trọng thời gian chờ:** áp local backoff+jitter và không gửi sớm hơn Retry-After; dừng nếu vượt deadline.
6. **Giới hạn max attempts và deadline tổng:** retry là phần của cùng một logical operation, không khởi động lại ngân sách vô hạn.
7. **Bảo vệ tài nguyên:** rate limit, bulkhead/concurrency, pool, circuit breaker và retry budget.
8. **Không chặn event loop:** dùng scheduler/timer reactive với WebClient, kiểm soát các luồng blocking của RestClient/JDK.
9. **Giữ ngữ nghĩa lỗi:** status, loại lỗi mạng, upstream request ID, số attempts và elapsed time.
10. **Kiểm thử cả kết quả lẫn số lượt gọi:** status xen kẽ, Retry-After xa, network failure, duplicate POST và cancellation.

**Ghi nhớ:** **408** là server không nhận kịp request hoàn chỉnh; **429** là tín hiệu giới hạn tốc độ; **5xx** có nhiều nguyên nhân và không đồng nghĩa tất cả đều có thể phục hồi bằng retry. **Retry-After là hướng dẫn thời gian**, còn quyết định **có được retry hay không** phải xét idempotency, trạng thái request, giới hạn tài nguyên và deadline. Một HTTP client tin cậy cần ưu tiên **không gây thêm tác dụng phụ hoặc làm upstream quá tải** khi mạng và dịch vụ trở nên bất ổn.

### Tài liệu tham khảo

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — 408, 5xx, Retry-After và tính idempotent của method.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — định nghĩa 429 Too Many Requests.
- [RFC 9110 — Retry-After](https://www.rfc-editor.org/rfc/rfc9110#section-10.2.3) — hai dạng delay-seconds và HTTP-date.
- [RFC 9110 — HTTP-date](https://www.rfc-editor.org/rfc/rfc9110#section-5.6.7) — định dạng thời gian trong HTTP.
- [Java SE 21 — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html) — xử lý response, timeout và API đồng bộ/bất đồng bộ.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — xử lý status và exception của RestClient/WebClient.
- [Project Reactor — Handling Errors and Retry](https://projectreactor.io/docs/core/release/reference/coreFeatures/error-handling.html) — retryWhen, backoff và cách tổ chức pipeline reactive.
