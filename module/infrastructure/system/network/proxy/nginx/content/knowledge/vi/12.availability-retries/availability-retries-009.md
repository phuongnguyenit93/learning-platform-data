# Phối hợp retry của client, Nginx và ứng dụng để tránh khuếch đại lưu lượng

Khi gọi API, một request có thể lỗi vì kết nối bị từ chối, backend tạm quá tải, timeout hoặc một thành phần phía sau không sẵn sàng. Cách phản ứng quen thuộc là **thử lại (retry)**. Tuy nhiên, trong kiến trúc nhiều tầng **client → Nginx reverse proxy → ứng dụng → database/dịch vụ khác**, nếu *mỗi tầng đều tự retry*, một request của người dùng có thể trở thành hàng chục lượt xử lý ở phía sau. Đúng lúc hệ thống đang quá tải, chính các retry lại làm tình trạng nặng hơn.

Ví dụ, mobile client gọi ba lần, Nginx thử tối đa hai upstream cho mỗi lần gọi, ứng dụng lại thử dịch vụ phía sau tối đa hai lượt. Kịch bản xấu nhất có thể tạo **3 × 2 × 2 = 12 lần gọi tới dịch vụ cuối** từ một hành động người dùng. Con số này chưa tính các request phụ, queue hoặc việc người dùng bấm lại nút.

Bài học thuộc chương **Khả dụng và thử lại**, module **NETWORK_PROXY_NGINX**. Trọng tâm là thiết kế một **chính sách retry chung** cho client, Nginx và ứng dụng: chọn tầng sở hữu retry, giới hạn ngân sách, đặt timeout và deadline, dùng backoff/jitter, giữ an toàn với thao tác ghi dữ liệu và quan sát retry qua access log. Nền tảng này liên hệ trực tiếp tới upstream, cân bằng tải, health check, TLS/HTTPS, request buffering, WebSocket, gRPC, giới hạn lưu lượng và chẩn đoán lỗi trước backend.

## 1. Mỗi tầng thấy một phần của sự cố

Sơ đồ hệ thống:

~~~mermaid
flowchart LR
    C["Mobile/Web client<br/>retry HTTP"] --> N["Nginx<br/>proxy_next_upstream"]
    N --> A["API backend<br/>retry dependency"]
    A --> D[("Database / dịch vụ khác")]
~~~

Ba tầng có thông tin và khả năng thử lại khác nhau:

| Tầng | Nhìn thấy gì? | Có thể thử lại gì? | Không thể tự biết chắc điều gì? |
| --- | --- | --- | --- |
| **Client** | Timeout, mã HTTP cuối, tình trạng mạng và thao tác người dùng | Gửi lại request HTTP hoàn chỉnh | Server đã commit giao dịch hay chưa nếu mất response |
| **Nginx** | Lỗi kết nối, timeout, phản hồi upstream và trạng thái gửi dữ liệu | Thử peer upstream khác khi điều kiện cho phép | Ý nghĩa nghiệp vụ của một POST; transaction đã commit hay chưa |
| **Ứng dụng** | Request, transaction, trạng thái dependency và lỗi nghiệp vụ | Thử lại thao tác phụ trợ có điều kiện | Client có đang tự retry hoặc tầng proxy đã thử mấy lần nếu không có trace |
| **Database/dependency** | Giao dịch và tính toàn vẹn dữ liệu cục bộ | Một số thao tác/transaction có thể thực thi lại theo điều kiện | Toàn bộ ý định người dùng và retry policy ở các tầng trước |

**Retry không phải failover hoàn chỉnh.** Nginx có thể thử một backend khác nếu không kết nối được tới backend đầu, nhưng điều đó không bảo đảm backend mới có dữ liệu giống backend cũ, request có thể phát lại an toàn, hoặc client còn đủ thời gian chờ.

Một hệ thống khả dụng cần trả lời trước bốn câu hỏi: **lỗi có tính tạm thời không**, **thao tác có an toàn khi lặp không**, **còn ngân sách thời gian/thử lại không**, và **retry có làm gia tăng quá tải không**.

## 2. Khuếch đại lưu lượng xảy ra như thế nào?

### 2.1. Nhân số attempt qua các tầng

Giả sử:

- Client: **1 lần ban đầu + 2 retry = tối đa 3 HTTP request**.
- Nginx: **tối đa 2 upstream attempt** cho mỗi request client.
- Ứng dụng: **tối đa 2 attempt** gọi dependency cho mỗi request backend.

Trong kịch bản mỗi nhánh đều đi đến hết giới hạn:

~~~text
Một hành động người dùng
    3 HTTP request từ client
      × 2 lần chọn/thử upstream ở Nginx
      × 2 lần gọi dependency ở ứng dụng
    = 12 dependency attempts
~~~

Nếu có **100 hành động/giây** với cùng kịch bản thất bại, dependency có thể chịu tới **1.200 attempt/giây**, trong khi lượng công việc có ích ban đầu chỉ tương đương 100 hành động/giây.

~~~mermaid
flowchart TD
    U["1 thao tác của người dùng"] --> C["Client: 3 HTTP attempts"]
    C --> N["Nginx: mỗi request thử tối đa 2 upstream"]
    N --> A["API: mỗi lần xử lý thử dependency tối đa 2 lần"]
    A --> R["Tối đa 12 dependency attempts"]
~~~

Đây là **giới hạn trường hợp xấu nhất** theo giả định toàn bộ attempt đi đến tầng tiếp theo. Nó không có nghĩa mỗi request luôn tạo 12 lần gọi: một số thất bại xảy ra trước khi kết nối tới backend, một số retry bị chặn vì deadline hoặc request không thể phát lại. Cách tính vẫn giúp thấy rủi ro nhân lên thay vì chỉ cộng thêm.

### 2.2. Retry storm và hiệu ứng đồng bộ

Một backend quá tải có thể trả 503 hoặc phản hồi chậm. Nếu hàng nghìn client cùng retry sau đúng 1 giây, hệ thống nhận một đợt tăng đột ngột đúng lúc chưa hồi phục. Thời gian phản hồi tiếp tục tăng, thêm request timeout, lại sinh vòng retry mới. Hiện tượng này thường được gọi là **retry storm** hoặc **thundering herd**.

Tăng số lần retry có thể làm tỷ lệ thành công của *một* request cải thiện khi lỗi rải rác, nhưng làm tỷ lệ thành công **của toàn hệ thống** giảm khi lỗi có tương quan và nguồn lực đã bão hòa. Cần quan sát đồng thời **lượng công việc hữu ích** và **lượng attempt phát sinh**.

### 2.3. Kỳ vọng attempt và trường hợp xấu nhất không giống nhau

Nếu một tầng retry tối đa ba attempt và xác suất lỗi ở mỗi attempt giả định độc lập là **p = 0,2**, số attempt kỳ vọng theo mô hình đơn giản:

~~~text
E[attempts] = 1 + p + p²
            = 1 + 0,2 + 0,04
            = 1,24
~~~

Đây chỉ là phép tính minh họa khi các lần thử có xác suất lỗi như nhau và độc lập. Trong thực tế, lỗi do backend quá tải thường **có tương quan**: lần thứ hai dễ thất bại vì cùng nguyên nhân với lần thứ nhất, nên mô hình độc lập có thể đánh giá quá lạc quan.

## 3. Phân loại lỗi trước khi quyết định retry

Không phải mọi mã lỗi đều cần được thử lại. Điều kiện quan trọng là lỗi **có thể hồi phục trong khoảng thời gian còn lại** và request **có thể lặp an toàn**.

| Tình huống | Retry có thể có ích? | Điều cần xác minh |
| --- | --- | --- |
| Không kết nối được đến một upstream | Có, nếu còn peer khỏe | Request chưa được xử lý bởi peer lỗi hay chưa |
| Timeout khi thiết lập kết nối | Có, với ngân sách nhỏ | Có đủ thời gian cho peer khác không |
| Timeout trong lúc chờ response | Cần rất thận trọng | Backend có thể đã nhận và commit thao tác |
| **502 Bad Gateway** | Có thể, nếu là sự cố tạm | Nguồn tạo 502, số lần thử và loại request |
| **503 Service Unavailable** | Có thể sau chờ, khi hệ thống hồi phục | Có Retry-After và tình trạng quá tải không |
| **504 Gateway Timeout** | Có thể, nhưng kết quả phía backend có thể không rõ | Backend đã thực hiện xong công việc chưa |
| **429 Too Many Requests** | Có thể sau khoảng chờ phù hợp | Chính sách quota, Retry-After, tránh vượt hạn mức |
| **500 Internal Server Error** | Tùy ứng dụng, thường không retry mù quáng | Lỗi tạm hay lỗi logic; POST có an toàn không |
| **400, 401, 403, 404** | Thường **không** | Sửa request, quyền, token hoặc route thay vì lặp |
| TLS certificate không hợp lệ | Không nên tự retry để bỏ qua xác minh | Chứng chỉ, CA, SNI, tên miền và cấu hình TLS |
| Client chủ động hủy request | Thường dừng | Tôn trọng hủy bỏ và tránh tạo tác vụ mồ côi |

**502/503/504 không mặc nhiên là tín hiệu retry cho tất cả phương thức.** Ví dụ, backend có thể xử lý thành công POST đặt hàng nhưng Nginx timeout khi đợi response; nếu client gửi lại POST mà không có idempotency key, đơn hàng có thể được tạo hai lần.

### 3.1. Phân biệt lỗi trước khi gửi và lỗi sau khi gửi

~~~text
Tình huống A:
Nginx -> backend A: kết nối TCP thất bại trước khi gửi request
                 -> có thể chọn backend B nếu cấu hình cho phép

Tình huống B:
Nginx -> backend A: POST /payments đã gửi body
backend A: commit giao dịch, nhưng response bị mất
Nginx/client: không biết chắc đã commit hay chưa
                 -> retry tùy tiện có thể tạo giao dịch trùng
~~~

Ở tình huống B, **mất response không chứng minh thất bại nghiệp vụ**. Đây là lý do kiểm soát retry của HTTP proxy không thể thay thế idempotency tại backend.

## 4. Phân công một tầng chịu trách nhiệm retry chính

Một quy ước đơn giản giúp tránh mỗi tầng nhân số attempt:

| Loại thao tác | Chủ sở hữu retry ưu tiên | Vai trò của Nginx | Vai trò của ứng dụng |
| --- | --- | --- | --- |
| GET/HEAD lấy dữ liệu, dễ phát lại | Client hoặc gateway theo chính sách đã thống nhất | Có thể thử peer khác **rất ít lần** khi lỗi kết nối/tạm | Không retry dependency lặp vô hạn |
| POST tạo tài nguyên/thanh toán | Client/ứng dụng có idempotency key và deadline rõ | Thường tắt retry sau lỗi upstream để tránh nhân attempt | Dùng ràng buộc duy nhất/transaction để chống trùng |
| Upload lớn/streaming body | Client có cơ chế resume/checkpoint ở mức nghiệp vụ | Tránh tự phát lại sau khi đã truyền body | Lưu tiến độ, checksum và xử lý hủy/tiếp tục |
| Job nền tiêu thụ từ queue | Worker/queue là tầng điều phối retry | Nginx thường không tham gia | Backoff, giới hạn số lần nhận lại, dead-letter queue |
| WebSocket/gRPC streaming | Client/protocol layer có hiểu trạng thái stream | Chuyển kết nối/stream theo khả năng module | Phục hồi session, replay theo offset nếu giao thức hỗ trợ |

**Chỉ một tầng retry chính** là một nguyên tắc thiết kế hữu ích, không phải quy tắc tuyệt đối cấm mọi retry khác. Chẳng hạn Nginx có thể thực hiện **một failover rất nhanh khi không kết nối được peer A**, còn client thực hiện **tối đa một retry đã giãn cách** nếu request GET thất bại. Điều quan trọng là **tổng ngân sách của toàn đường đi được tính và đo**, không để mỗi tầng độc lập dùng ba lần thử.

### 4.1. Một hợp đồng retry có thể ghi rõ

~~~text
Đối với GET /api/catalog:
  Client: tối đa 2 HTTP attempts tổng cộng, có jitter;
          dừng khi quá deadline 2 giây.
  Nginx: tối đa 2 upstream attempts tổng cộng;
          chỉ khi lỗi phù hợp và chưa trả response.
  Backend: không retry thêm API đồng bộ khác không giới hạn.

Đối với POST /api/orders:
  Client: có thể retry theo idempotency key, deadline rõ.
  Nginx: không tự retry sang upstream khác.
  Backend: ghi nhận idempotency key bằng thao tác nguyên tử.
~~~

Đây là **ví dụ hợp đồng**, không phải mặc định chung cho mọi dịch vụ. Các con số cần dựa trên SLA, latency thực và khả năng xử lý của backend.

## 5. Ngân sách retry: attempts, thời gian và lượng retry

Có ít nhất ba giới hạn phải xét cùng nhau:

1. **Attempt budget:** tối đa bao nhiêu lần thử (bao gồm lần đầu).
2. **Deadline/time budget:** còn bao nhiêu thời gian từ khi người dùng bắt đầu request tới khi cần kết quả.
3. **Retry traffic budget:** toàn cụm được phép phát sinh thêm bao nhiêu lượt thử so với traffic hữu ích.

Nếu một client cho phép ba attempts, Nginx cho phép hai attempts, backend cũng hai attempts, ta có thể vẫn tạo 12 downstream attempts khi mọi ngưỡng đều hợp lệ riêng lẻ. Vì vậy, **mỗi tầng cần biết vai trò của mình trong tổng ngân sách**.

### 5.1. Phân biệt attempt và retry

~~~text
Attempt #1 = lời gọi đầu tiên
Retry #1   = attempt #2
Retry #2   = attempt #3

Tối đa 3 attempts = tối đa 2 retries.
~~~

Trong Nginx, **proxy_next_upstream_tries 2** giới hạn **tổng số lần thử upstream** ở tối đa 2, **không phải lần đầu cộng thêm hai retry**. Sự khác biệt này cần được giải thích thống nhất khi viết runbook.

### 5.2. Budget theo thời gian

Ví dụ request người dùng có deadline **2.500 ms**:

~~~text
T = 0 ms:     Client bắt đầu attempt #1
T = 600 ms:   Nhận lỗi tạm
T = 600-850:  Chờ backoff + jitter
T = 850 ms:   Bắt đầu attempt #2
T = 1.900 ms: Nhận kết quả hoặc lỗi
T = 2.500 ms: Deadline cuối từ góc nhìn client
~~~

Nếu còn **100 ms** trước deadline trong khi một attempt mới cần ít nhất vài trăm mili giây để có cơ hội hoàn tất, retry mới chỉ tăng tải mà hầu như không giúp người dùng. Tầng quyết định retry cần so sánh **thời gian còn lại** với **chi phí dự kiến** của lần thử tiếp theo.

**Deadline tổng của client không tự động truyền sang Nginx và backend.** Nếu ứng dụng dùng header deadline hoặc metadata tracing, phải xác định bên nào tạo giá trị, bên nào đáng tin và cách tính đồng hồ. Client có thể đã ngắt kết nối trong khi backend vẫn đang làm việc, nên việc hủy phải được thiết kế và đo thay vì cho rằng mọi tầng tự dừng ngay.

### 5.3. Budget theo tỷ lệ traffic

Một ví dụ vận hành có thể giới hạn tổng retry còn **không quá 5% số lời gọi gốc trong một cửa sổ** khi hệ thống bình thường; khi phát hiện quá tải, giảm mạnh hoặc tạm ngừng retry. **5% là ngưỡng minh họa, không phải chuẩn áp dụng cho mọi dịch vụ**.

Ngân sách này khác với giới hạn mỗi request: dù mỗi client chỉ retry một lần, hàng triệu client cùng retry vẫn có thể tạo đợt traffic khổng lồ. Tại quy mô hệ thống cần có admission control, rate limiting và theo dõi **retry attempts / original requests**.

## 6. Exponential backoff và jitter để tránh đồng bộ

Thử lại ngay lập tức thường không có ích khi server vẫn bận. **Exponential backoff** tăng khoảng chờ giữa các retry; **jitter** thêm yếu tố ngẫu nhiên để nhiều client không cùng thử lại đúng một thời điểm.

Ví dụ:

~~~text
base_delay = 100 ms
cap_delay  = 2.000 ms

Không jitter:
  Sau lỗi 1: 100 ms
  Sau lỗi 2: 200 ms
  Sau lỗi 3: 400 ms
  Sau lỗi 4: 800 ms
  Sau lỗi 5: 1.600 ms
  Sau lỗi 6: 2.000 ms (đụng cap)
~~~

Một lựa chọn là **full jitter**: với lần retry thứ k, chọn ngẫu nhiên khoảng chờ từ **0** đến **min(cap, base × 2^(k−1))**. Dùng số ngẫu nhiên của từng client giúp giảm khả năng đồng loạt đổ request lên backend.

~~~text
function nextRetryDelay(retryIndex, remainingBudget):
    rawCap = min(maxDelay, baseDelay * 2^(retryIndex - 1))
    delay = randomUniform(0, rawCap)
    if delay + estimatedAttemptTime >= remainingBudget:
        return NO_RETRY
    return delay
~~~

Đây là **pseudocode**, không phải mã sản xuất đầy đủ. Cần bổ sung cách tạo số ngẫu nhiên, xử lý hủy, điều kiện retry theo status/method và cập nhật deadline từ đồng hồ phù hợp.

### 6.1. Tôn trọng Retry-After khi phù hợp

Response **429** hoặc **503** có thể chứa:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 5
~~~

Giá trị **5** nghĩa là đợi khoảng **5 giây** trước khi thử lại; Retry-After còn có thể ở dạng **HTTP-date**. Client nên tôn trọng tín hiệu hợp lệ, đồng thời áp dụng **deadline** của request và giới hạn tổng retry. Nếu thời gian chờ vượt quá deadline thì **dừng**, không đánh đổi bằng retry ngay.

Một số hệ thống có thể kết hợp Retry-After với jitter/budget. Đừng coi Retry-After là mệnh lệnh buộc client phải retry hoặc tiếp tục một tác vụ đã bị hủy. Khi backend thật sự quá tải, **giảm traffic có ích hơn retry sớm**.

### 6.2. Jitter không sửa được thao tác không an toàn

Backoff làm giảm đồng bộ, **không biến POST thanh toán thành idempotent**, không thể chứng minh backend chưa commit và không cứu được request khi timeout vượt deadline. Chọn lỗi và ranh giới retry trước, sau đó mới tính lịch chờ.

## 7. Idempotency: điều kiện trước khi retry thao tác ghi

**Idempotency** nghĩa là việc áp dụng một thao tác nhiều lần có **hiệu ứng dự kiến tương đương** với áp dụng một lần. Nó khác với việc mọi response lặp lại đều có cùng status hoặc cùng body.

| HTTP method | Ngữ nghĩa theo HTTP | Cần chú ý khi retry |
| --- | --- | --- |
| GET / HEAD | Safe và idempotent theo ngữ nghĩa chuẩn | Vẫn có thể tốn CPU, kích hoạt tính toán, log hoặc rate limit |
| PUT | Idempotent theo ngữ nghĩa chuẩn khi biểu diễn cùng trạng thái tài nguyên | Ứng dụng phải thực thi đúng hợp đồng; có thể xung đột version |
| DELETE | Idempotent về hiệu ứng dự kiến | Response lần sau có thể khác (204 rồi 404); side effect phụ vẫn cần thiết kế |
| POST | **Không idempotent theo mặc định** | Tạo đơn, thanh toán, gửi email có thể bị lặp |
| PATCH | Không bảo đảm idempotent theo mặc định | Tùy patch operation và điều kiện đồng thời |

Đừng cho rằng PUT/DELETE trên một ứng dụng tùy ý chắc chắn an toàn: backend có thể có lỗi hoặc tác dụng phụ không phù hợp hợp đồng. Cần dựa vào hành vi thực tế, không chỉ tên phương thức.

### 7.1. Idempotency key cho POST

Client gửi:

~~~http
POST /api/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: 7f83f3a5-9e9a-4e19-a04a-6df49d129854

{"orderId":"O-42","amount":100000}
~~~

Ứng dụng lưu thông tin về một **thao tác logic** theo khóa này. Khi request tương tự được lặp lại:

1. Kiểm tra người dùng/tenant và quyền trước khi chấp nhận.
2. Tra khóa idempotency trong phạm vi hợp lệ, ví dụ **tenant + operation + key**.
3. Nếu đã có kết quả hoàn tất của **cùng nội dung yêu cầu**, trả lại kết quả đã ghi thay vì tạo giao dịch mới.
4. Nếu cùng khóa nhưng payload khác, trả lỗi xung đột theo hợp đồng API.
5. Nếu request đầu đang xử lý, xử lý cạnh tranh bằng transaction, unique constraint hoặc state machine; không để hai worker cùng commit.

**Khóa phải được ghi/khóa nguyên tử với thao tác nghiệp vụ** hoặc có cơ chế nhất quán tương đương. Chỉ kiểm tra khóa trong memory của một backend không đủ khi Nginx cân bằng tải sang nhiều instance. Cần xác định thời hạn lưu, cách dọn và độ an toàn khi client retry sau timeout dài.

### 7.2. Trường hợp kết quả mơ hồ

~~~mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant A as Backend A
    participant DB as Database
    C->>N: POST /payments + Idempotency-Key K
    N->>A: POST /payments + K
    A->>DB: Commit giao dịch K
    DB-->>A: Đã commit
    Note over A,N: Mất kết nối hoặc timeout khi gửi response
    N-->>C: 504 (client chưa rõ kết quả)
    C->>N: Retry POST với cùng K
    N->>A: POST với K
    A->>DB: Tra kết quả đã commit cho K
    DB-->>A: Kết quả giao dịch cũ
    A-->>C: Kết quả tương ứng, không tạo thêm thanh toán
~~~

Đây là lý do **idempotency bảo vệ tính đúng đắn**, còn retry budget/backoff bảo vệ **tải hệ thống**. Cần cả hai. Nếu kết quả mơ hồ, trong một số API cách tốt hơn là **tra cứu trạng thái giao dịch theo mã yêu cầu** thay vì liên tục POST lại.

### 7.3. Redirect không giống retry

HTTP **307/308** có thể yêu cầu client gửi request tới URL khác mà giữ method/body; đó là **redirect**, không phải Nginx tự retry lên upstream. Khi qua nhiều tầng proxy, mọi cơ chế **redirect, retry của SDK, retry của Nginx và ứng dụng** đều có thể làm tăng số attempt thực tế. Theo dõi chúng riêng, tránh chỉ tính proxy_next_upstream.

## 8. Nginx có thể retry upstream bằng proxy_next_upstream như thế nào?

Trong HTTP reverse proxy, các chỉ thị chính:

~~~nginx
proxy_next_upstream error timeout http_502 http_503 http_504;
proxy_next_upstream_tries 2;
proxy_next_upstream_timeout 1500ms;
~~~

Ý nghĩa:

- **proxy_next_upstream** quy định **loại điều kiện** cho phép xem xét chuyển request sang peer khác. Các token như **error**, **timeout**, **http_502**, **http_503**, **http_504** có ý nghĩa riêng.
- **proxy_next_upstream_tries 2** giới hạn tối đa **hai upstream attempts tổng cộng** cho request, nếu còn peer đủ điều kiện.
- **proxy_next_upstream_timeout 1500ms** giới hạn thời gian cho cơ chế chuyển sang peer khác theo chỉ thị này; **không phải deadline tổng tuyệt đối của toàn bộ xử lý HTTP** ở client/backend.

Mặc định thông thường của proxy_next_upstream là **error timeout**. Muốn retry theo một HTTP status cụ thể phải khai báo token phù hợp trong cấu hình, không suy rằng mọi HTTP 5xx đều tự động được thử lại. Danh sách token được hỗ trợ có thể khác theo phiên bản Nginx; cần xem tài liệu/cấu hình Nginx đúng bản đang chạy.

### 8.1. Retry chỉ khi còn có thể thay response

Nginx chỉ có thể chuyển sang peer khác nếu **chưa bắt đầu gửi response HTTP tới client**. Một khi đã gửi status/header hoặc một phần body, không thể thay bằng phản hồi từ peer khác mà không làm hỏng giao thức hoặc dữ liệu mà client đã thấy.

Ngoài ra, với **request có body đã bắt đầu được gửi tới backend**, Nginx có thể không có khả năng thử peer khác, nhất là khi **proxy_request_buffering off** và body đang được stream trực tiếp. Vì thế chỉ thị proxy_next_upstream không thể bảo đảm retry thành công trong mọi trường hợp.

### 8.2. non_idempotent là tùy chọn cần thận trọng

Nginx có cờ **non_idempotent** trong proxy_next_upstream. Với cấu hình thông thường, Nginx không tùy ý retry các phương thức không idempotent như POST khi request đã được gửi tới một upstream. Việc bật **non_idempotent** nới lỏng bảo vệ này trong một số trường hợp và có thể dẫn đến xử lý trùng nếu backend đã thực hiện thao tác.

**Không bật non_idempotent chỉ để giảm lỗi 502/504 của POST.** Nếu thực sự cần failover với thao tác ghi, phải có idempotency end-to-end, mô hình lỗi được kiểm chứng, giới hạn attempts và logging rõ ràng.

Ngay cả khi không bật non_idempotent, vẫn không được kết luận Nginx **không bao giờ** thử lại POST: một lỗi kết nối xảy ra **trước khi request được gửi** có thể được xử lý khác với lỗi xảy ra sau khi đã gửi. Chính sách an toàn cho API ghi thường cần chặt hơn, ví dụ **proxy_next_upstream off** ở location ghi khi muốn sở hữu retry tại ứng dụng/client.

### 8.3. Trạng thái upstream không đồng nhất với mã client nhận

Một request có thể:

~~~text
Nginx -> peer A: 503
Nginx -> peer B: 200
Client cuối cùng nhận: 200
~~~

Trong access log Nginx, **$status** có thể là **200**, còn **$upstream_status** ghi cả chuỗi **503, 200**, **$upstream_addr** cho thấy hai backend đã được thử. Nếu chỉ nhìn tỷ lệ response 200 phía client, ta sẽ bỏ sót dấu hiệu một backend liên tục thất bại và Nginx đang tạo thêm tải bằng retry.

## 9. Cấu hình Nginx: cho phép failover nhỏ với GET, chặn với POST

Ví dụ dưới đây mô tả **hai loại API có chính sách khác nhau**. Đặt upstream ở **ngữ cảnh http**, và server/location trong cấu hình Nginx hợp lệ. Tên miền, địa chỉ và timeout là minh họa cần điều chỉnh theo ứng dụng thật.

~~~nginx
upstream read_pool {
    server 10.0.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=2 fail_timeout=10s;
    keepalive 16;
}

upstream write_pool {
    server 10.0.2.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.2.12:8080 max_fails=2 fail_timeout=10s;
}

server {
    listen 443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/certs/api-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/api.key;

    # Nhóm đọc: GET/HEAD, được phép tối đa 2 upstream attempts.
    location ^~ /api/catalog/ {
        limit_except GET {
            deny all;
        }

        proxy_pass http://read_pool;
        proxy_http_version 1.1;
        proxy_set_header Connection "";
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 300ms;
        proxy_send_timeout 2s;
        proxy_read_timeout 800ms;
        proxy_next_upstream error timeout http_502 http_503 http_504;
        proxy_next_upstream_tries 2;
        proxy_next_upstream_timeout 1500ms;
    }

    # Nhóm ghi: retry do client/API thiết kế dựa trên idempotency key.
    location ^~ /api/payments/ {
        proxy_pass http://write_pool;
        proxy_request_buffering on;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 300ms;
        proxy_send_timeout 2s;
        proxy_read_timeout 2s;
        proxy_next_upstream off;
    }
}
~~~

**Điểm cần quan sát:**

- **GET/HEAD** được phép tối đa **hai lần thử upstream**; hai backend phải tương đương về dữ liệu và API contract.
- **POST thanh toán** không tự failover bằng proxy_next_upstream; tầng ứng dụng phải xử lý idempotency và client thực hiện retry có điều kiện.
- **proxy_read_timeout** và **proxy_send_timeout** là các timeout giữa những thao tác I/O tương ứng, **không phải giới hạn tổng tuyệt đối của cả request**.
- **proxy_next_upstream_timeout** chỉ giới hạn thời gian chuyển peer; nó không biến cấu hình trên thành cam kết hoàn tất toàn request trong 1.500 ms.
- **X-Request-ID** hỗ trợ ghép log một request tại Nginx và backend; mỗi client retry có thể tạo request Nginx mới với ID mới.
- Cấu hình giả định Nginx trực tiếp nhận TLS; nếu có CDN/LB, cần thiết kế lại forwarded headers và giới hạn nguồn tin cậy.

**Lưu ý về phương thức:** **limit_except GET** cũng cho phép HEAD theo quy tắc của Nginx; ví dụ dùng nó để ngăn request ghi vào nhánh được thiết kế chỉ phục vụ đọc. Trong hệ thống thật, quyết định HTTP method hợp lệ cần phù hợp với API contract và các tầng xác thực.

Không nên copy timeout ngắn một cách máy móc: một truy vấn đọc có p99 trên 800 ms sẽ bị proxy hủy quá sớm, làm tăng retry vô ích.

## 10. proxy_request_buffering, upload và nguy cơ phát lại body

Mức độ an toàn khi retry còn phụ thuộc request body đã đi tới backend đến đâu.

### 10.1. Buffering on

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    proxy_request_buffering on;
    proxy_pass http://upload_pool;
}
~~~

Khi **on** (hành vi mặc định thông thường), Nginx thường nhận toàn bộ body từ client trước khi chuyển request lên upstream. Điều này có thể tạo điều kiện **thử một peer khác** nếu lỗi phát sinh trước hoặc trong giai đoạn mà Nginx vẫn có thể phát lại request an toàn theo cơ chế của nó, nhưng không thay thế được việc đánh giá idempotency. Đổi lại, Nginx có thể tốn RAM/tệp tạm và backend bắt đầu xử lý muộn hơn.

### 10.2. Buffering off

~~~nginx
location /api/upload/ {
    client_max_body_size 100m;
    proxy_request_buffering off;
    proxy_http_version 1.1;
    proxy_pass http://upload_pool;
}
~~~

Khi **off**, body có thể được stream sang upstream trong lúc client còn upload. Nếu đã bắt đầu chuyển body, Nginx thường **không thể thử một peer khác** cho cùng request. Đây là lựa chọn giảm buffering khi backend hỗ trợ streaming, không phải giải pháp làm retry chắc chắn hơn.

Khi client dùng HTTP/1.1 chunked transfer encoding, hành vi buffering còn chịu ảnh hưởng của HTTP version được cấu hình tới upstream; ví dụ đặt **proxy_http_version 1.1** để tránh một số trường hợp Nginx vẫn phải đệm body.

### 10.3. Upload lớn cần quy trình phục hồi riêng

Một file upload 500 MiB có thể bị ngắt sau khi backend nhận 490 MiB. Retry lại toàn bộ từ đầu vừa tốn băng thông, vừa có thể tạo dữ liệu trùng hoặc file hỏng. Các thiết kế phù hợp hơn:

- Upload theo **chunk** và định danh upload session.
- Có **offset/checksum** và khả năng hỏi backend đã nhận bao nhiêu byte.
- Quy định các chunk có idempotency key hoặc điều kiện ghi vào offset.
- Dọn upload dở theo chính sách; client tôn trọng hủy và deadline.

Khi dùng WebSocket, SSE hoặc gRPC streaming, cũng không thể suy rằng proxy_next_upstream sẽ phát lại nguyên một stream đã bị ngắt. Cần cơ chế reconnect/resume ở giao thức hoặc ứng dụng.

## 11. Ứng dụng retry dependency và database như thế nào?

Ngay cả khi Nginx chỉ thử một peer, ứng dụng vẫn có thể tự khuếch đại tải phía sau bằng các retry nội bộ.

Ví dụ:

~~~text
Client gửi 1 POST /checkout
    |
Nginx chuyển 1 lần tới backend
    |
Backend gọi inventory-service: 3 attempts
    |
Backend gọi payment-service: 3 attempts
~~~

Trong ví dụ này, không nhất thiết có **9 attempts đến cùng một dependency**: đó là hai dependency khác nhau. Nhưng một checkout có thể tạo đến **6 outbound calls** chỉ cho hai thao tác phụ trợ, khiến tổng latency và tải tăng. Nếu mỗi dependency lại có retry sâu hơn, khuếch đại tiếp tục xảy ra.

### 11.1. Phân loại lỗi phụ trợ

- **Lỗi kết nối thoáng qua** trước khi request gửi đi có thể thử lại giới hạn.
- **Database deadlock hoặc serialization failure** có thể cho phép retry **toàn transaction** theo cơ chế phù hợp với database, với giới hạn nhỏ và backoff.
- **Ràng buộc duy nhất bị vi phạm** thường là xung đột dữ liệu thật, không phải lỗi tạm để retry mù.
- **Timeout khi đang ghi** có thể khiến trạng thái commit mơ hồ; cần query trạng thái/idempotency.
- **Hết kết nối, pool cạn, CPU cao** thường là dấu hiệu quá tải; retry thêm có thể làm tình hình tệ hơn.

Ứng dụng cần trả lỗi phù hợp cho client, chứ không giấu mọi thất bại bằng retry kéo dài. Nếu đã biết dependency quá tải, **fail fast** hoặc trả 503/429 có kiểm soát đôi khi tốt hơn chiếm tài nguyên chờ.

### 11.2. Circuit breaker, concurrency limit và queue

Circuit breaker là cơ chế ngừng hoặc hạn chế các attempt tới dependency khi tỷ lệ lỗi vượt ngưỡng, sau đó thăm dò phục hồi có kiểm soát. Concurrency limit giới hạn số request đang xử lý đồng thời. Queue giúp san tải theo thời gian nhưng cũng cần giới hạn chiều dài, tuổi message và số lần redelivery.

Các tính năng này có thể được triển khai trong **ứng dụng, SDK, service mesh hoặc proxy chuyên dụng**. Không nên khẳng định Nginx Open Source tự có đầy đủ circuit breaker nghiệp vụ chỉ nhờ max_fails/fail_timeout; các tham số upstream đó chủ yếu hỗ trợ nhận biết **thất bại giao tiếp thụ động**.

## 12. Health/failover: không nhầm với retry vô hạn

Trong upstream:

~~~nginx
upstream api_pool {
    server 10.0.1.11:8080 max_fails=2 fail_timeout=10s;
    server 10.0.1.12:8080 max_fails=2 fail_timeout=10s;
}
~~~

- **max_fails=2** và **fail_timeout=10s** kiểm soát việc Nginx tạm coi một peer không khả dụng khi ghi nhận đủ thất bại theo quy tắc của upstream.
- Những lỗi được tính có liên quan tới cấu hình **proxy_next_upstream** và loại phản hồi; không phải HTTP status nào cũng được xem là một failed attempt.
- Đây là cơ chế **passive failure detection**, không đồng nghĩa Nginx đã chủ động gọi endpoint /health và kiểm tra dữ liệu nghiệp vụ.
- Khi peer bị tạm loại, các peer còn lại có thể nhận nhiều lưu lượng hơn, dẫn đến **cascading overload** nếu tổng công suất không đủ.

Nếu một backend vẫn mở TCP port nhưng ứng dụng hết worker và phản hồi cực chậm, chỉ kiểm tra kết nối TCP thành công không đủ để kết luận backend khỏe. Cần theo dõi **latency, saturation, error rate, request concurrency và upstream attempts**.

### 12.1. Retry sang peer khác chỉ hiệu quả khi peer khác thực sự độc lập

Nếu hai backend chung database đang quá tải, retry từ A sang B không giải quyết gốc rễ; B lại gửi truy vấn vào cùng database. Khi hệ thống có **shared bottleneck**, chuyển peer làm tăng thêm request vào điểm nghẽn.

Một chính sách tốt cần biết lỗi **cục bộ tại peer** hay **toàn cụm/dependency**. Lỗi kết nối đơn lẻ của A có thể được failover sang B; lỗi database chung thường cần giảm tải, giãn cách và trả thông báo thất bại có kiểm soát.

## 13. Rate limit, load shedding và Retry-After

Mục tiêu của retry không chỉ là thêm cơ hội thành công cho một request, mà còn phải **không làm sập hệ thống đang suy yếu**.

Nginx có thể giới hạn HTTP request theo một khóa phù hợp, ví dụ IP client đã được xác định đáng tin cậy:

~~~nginx
# Trong ngữ cảnh http.
limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;

server {
    listen 80;
    server_name api.example.test;

    location /api/ {
        limit_req zone=api_per_ip burst=20 nodelay;
        limit_req_status 429;
        proxy_pass http://api_pool;
    }
}
~~~

Đây là **ví dụ định dạng**, cần upstream api_pool hợp lệ ở ngữ cảnh http và chính sách xác thực/phân quyền phù hợp. **limit_req_status 429** khiến Nginx dùng 429 cho request bị giới hạn, nhưng **không tự bảo đảm có Retry-After** trong phản hồi. Nếu muốn gửi Retry-After, phải thiết kế cách sinh header chính xác cho response bị giới hạn thay vì thêm header đó cho mọi response một cách vô điều kiện.

Các lưu ý:

- Nếu Nginx sau CDN/LB nhưng chưa cấu hình trusted realip, **$binary_remote_addr** có thể là IP của LB và gộp tất cả người dùng vào một hạn mức.
- Nếu tin X-Forwarded-For từ client không kiểm soát, attacker có thể giả IP để vượt giới hạn.
- Rate limiting theo IP không thay thế quota theo user/account/API key trong ứng dụng.
- Khi quá tải nghiêm trọng, **từ chối có kiểm soát** và trả 429/503 có thông tin chờ phù hợp thường tốt hơn nhận mọi request rồi timeout.
- Những client không tôn trọng Retry-After và backoff vẫn có thể tạo retry storm; cần bảo vệ cả tại edge và backend.

**Load shedding** nghĩa là chủ động không nhận thêm một phần công việc khi tài nguyên đã bão hòa. Nó có thể cải thiện tổng tỷ lệ thành công bằng cách giữ hệ thống phục vụ tốt lượng request còn trong khả năng xử lý, thay vì để mọi request đều chậm và timeout.

## 14. Logging và metric: đo số attempt thật sự

### 14.1. Nginx access log có thể thấy nhiều upstream trong một request

Ví dụ trong ngữ cảnh **http**:

~~~nginx
log_format retry_trace
    'request_id="$request_id" '
    'request="$request" status=$status '
    'upstream_addr="$upstream_addr" '
    'upstream_status="$upstream_status" '
    'upstream_time="$upstream_response_time" '
    'request_time=$request_time';

access_log /var/log/nginx/retry-trace.log retry_trace;
~~~

Một bản ghi có thể cho biết:

~~~text
request="GET /api/catalog/items HTTP/1.1"
status=200
upstream_addr="10.0.1.11:8080, 10.0.1.12:8080"
upstream_status="503, 200"
~~~

Nó có nghĩa Nginx đã thử nhiều upstream và cuối cùng trả 200. **Không kết luận toàn bộ đường đi hoàn toàn khỏe chỉ từ status=200**.

### 14.2. Correlation ID xuyên các lần retry

**$request_id** hữu ích để liên kết log **một request đến Nginx** với các upstream attempts tương ứng khi Nginx chuyển X-Request-ID. Tuy nhiên **client retry tạo request HTTP mới**, nên thường phát sinh **$request_id mới**. Nếu muốn nhóm các attempt thuộc cùng một hành động logic, client/ứng dụng cần một **operation ID hoặc trace ID ổn định** được kiểm soát và backend ghi nhận.

Đừng đồng nhất request ID với idempotency key:

| Định danh | Thường đại diện | Phạm vi |
| --- | --- | --- |
| **X-Request-ID / $request_id** | Một HTTP request qua gateway | Phân tích log và thời gian xử lý |
| **Trace ID** | Một chuỗi xử lý qua các dịch vụ | Observability phân tán |
| **Idempotency-Key** | Một thao tác nghiệp vụ có thể được gửi lại | Chống tác dụng phụ trùng |

Các ID do client cung cấp là đầu vào không hoàn toàn đáng tin: cần ràng buộc độ dài/định dạng, phạm vi tenant và tránh chấp nhận tùy ý một giá trị làm bằng chứng quyền truy cập.

### 14.3. Các metric nên có

- **original requests/s** và **HTTP attempts/s** ở client/gateway.
- **upstream attempts per incoming request** của Nginx.
- **retry rate** theo nguyên nhân: error, timeout, HTTP 502/503/504/429.
- **retry success rate**: phần request có retry rồi thành công, tách khỏi success rate tổng.
- **p50/p95/p99 latency**, deadline exceeded và cancel.
- **backend saturation**: CPU, memory, active connections, queue depth, DB pool.
- **request body size**, số upload đang stream và tệp tạm của Nginx.
- **idempotency dedup hits**, xung đột key và số giao dịch được tạo.
- **load shedding**, 429/503 và Retry-After được gửi/tôn trọng.

Cần tránh dùng **số response 200 của client** làm thước đo duy nhất: retry có thể che lỗi backend một thời gian trong khi tài nguyên tiếp tục cạn.

## 15. Lab: chứng minh retry tại Nginx và quan sát khuếch đại

Lab dưới đây **chỉ dùng GET** để tránh tác dụng phụ nghiệp vụ. Nó tạo hai backend Nginx giả lập:

- **A** luôn trả HTTP 503.
- **B** luôn trả HTTP 200.
- Một reverse proxy sử dụng upstream round robin và được phép retry trên **http_503**, tổng tối đa **2 upstream attempts**.

Ví dụ đặt trong **ngữ cảnh http** của Nginx thử nghiệm, với ba cổng localhost chưa được sử dụng.

~~~nginx
upstream retry_lab_pool {
    # Chỉ trong lab: tắt đếm lỗi thụ động để A luôn có thể được chọn.
    server 127.0.0.1:19093 max_fails=0;
    server 127.0.0.1:19094 max_fails=0;
}

server {
    listen 127.0.0.1:19093;
    server_name _;
    default_type text/plain;
    location / {
        return 503 "backend=A; simulated unavailable\n";
    }
}

server {
    listen 127.0.0.1:19094;
    server_name _;
    default_type text/plain;
    location / {
        return 200 "backend=B; success\n";
    }
}

server {
    listen 127.0.0.1:18093;
    server_name _;

    location /read/ {
        limit_except GET {
            deny all;
        }
        proxy_pass http://retry_lab_pool;
        proxy_next_upstream error timeout http_503;
        proxy_next_upstream_tries 2;

        # Chỉ cho lab, không nên công khai địa chỉ upstream ở production.
        add_header X-Lab-Upstream $upstream_addr always;
        add_header X-Lab-Upstream-Status $upstream_status always;
    }
}
~~~

**max_fails=0 trong lab** nhằm tránh Nginx tạm loại A sau một số thất bại, để dễ lặp lại thí nghiệm. Không nên xem việc tắt failure accounting là khuyến nghị cấu hình production.

### 15.1. Kiểm tra từng backend và proxy

~~~bash
sudo nginx -t
sudo nginx -s reload

# Hai backend giả lập:
curl -i http://127.0.0.1:19093/read/item
curl -i http://127.0.0.1:19094/read/item

# Gọi qua reverse proxy:
curl -i http://127.0.0.1:18093/read/item
~~~

Backend A trả 503, B trả 200. Khi proxy chọn A đầu tiên, response cuối **có thể là 200** vì Nginx thử B sau 503. Header **X-Lab-Upstream-Status** có thể cho thấy **503, 200**, còn **X-Lab-Upstream** cho thấy hai địa chỉ backend được gọi.

Khi proxy chọn B ngay từ đầu, nó có thể trả 200 mà **không cần retry**, và header chỉ có một peer. Việc quan sát khác nhau giữa các request là dự kiến khi dùng round robin.

### 15.2. Quan sát nhiều request

~~~bash
for i in $(seq 1 10); do
    curl -sS -i http://127.0.0.1:18093/read/item
done
~~~

So sánh những response có **một** upstream attempt với response có **hai** attempts. Nếu thêm access log theo phần 14 trong môi trường thử nghiệm, có thể đếm upstream attempts trên mỗi request. Không lấy số HTTP 200 cuối cùng làm thước đo backend A đã khỏe.

### 15.3. Tắt retry để nhìn rõ lỗi gốc

Thay ở location /read/:

~~~nginx
proxy_next_upstream off;
~~~

Sau **nginx -t** và reload, request chọn A sẽ trả 503, request chọn B trả 200. Bước này minh họa việc Nginx trước đó đã **che một số lỗi A bằng cách chọn peer B**, đồng thời tạo thêm request nội bộ. Không thử với thao tác thanh toán thật.

### 15.4. Vì sao lab chưa mô phỏng retry storm thật?

Ba server đều chạy cục bộ, response rất nhanh và không có CPU/DB bị quá tải. Lab chỉ giúp quan sát **retry condition**, **attempt count** và **status cuối**. Muốn đánh giá retry storm và backoff, cần môi trường kiểm thử tải có kiểm soát, backend riêng và metric về saturation. Không dùng kịch bản cố tình gây bão request trên production hoặc mạng không được phép.

## 16. Sự cố thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Traffic backend tăng vọt khi lỗi xuất hiện | Client, proxy và ứng dụng cùng retry | Vẽ lại số attempt ở mỗi tầng, giới hạn retry budget tổng |
| Client nhận 200 nhưng backend có nhiều 503 | Nginx retry sang peer khác | Xem $upstream_status, $upstream_addr, retry success rate |
| POST tạo hai đơn/thanh toán | Client retry khi kết quả mơ hồ, thiếu idempotency | Dùng idempotency key, transaction và tra cứu trạng thái |
| Timeout càng nhiều khi tăng retry | Backoff thiếu, timeout dài, shared bottleneck | Giảm attempt, giãn cách và load shedding |
| Nginx không thử peer khác dù cấu hình proxy_next_upstream | Đã trả response, body streaming, không còn peer/tries hoặc lỗi không nằm trong flags | Kiểm tra log, request buffering, status và budget |
| Một lỗi 500 không được Nginx retry | http_500 chưa được cấu hình, hoặc không phù hợp | Xác định lỗi tạm/logic trước khi cân nhắc flag |
| Backend liên tục bị chọn dù trả 503 | max_fails/fail_timeout hoặc cấu hình failed attempts chưa đúng; lab có max_fails=0 | Xem upstream config và quy tắc tính thất bại |
| Client retry ngay khi gặp 429 | Client không xử lý Retry-After | Thêm backoff và deadline, kiểm thử SDK |
| 504 sau khi backend đã xử lý | Response mất/timeout khiến kết quả mơ hồ | Tra cứu operation ID, idempotency; không gửi lại mù |
| Lỗi chỉ ở giờ cao điểm | Tải cơ sở vượt công suất, retry làm tăng saturation | Giảm tải, đo queue/CPU/DB pool và capacity |
| p99 latency tăng dù nhiều retry thành công | Nhiều attempts nối tiếp làm tốn deadline | Giảm attempt và đặt timeout theo từng bước hợp lý |
| gRPC stream/WS bị ngắt không tự phục hồi | Retry HTTP upstream không phát lại phiên đã mở | Reconnect/resume ở client/app, bảo vệ state phiên |
| Nginx log thiếu liên kết giữa các client retry | Mỗi request có $request_id khác nhau | Dùng operation ID/trace ID ổn định, kiểm soát dữ liệu đầu vào |
| 429 do limit_req tác động mọi user | Nginx sau LB nhìn IP LB thay vì IP client | Cấu hình trusted realip, kiểm tra key hạn mức |

**Thứ tự điều tra:** xác định loại lỗi và tầng tạo lỗi → đo số attempts thực tế ở từng tầng → xác định thao tác có thể lặp an toàn không → so deadline với thời gian thực → đo tải của dependency chung → điều chỉnh một tầng retry và xác minh lại.

## 17. Checklist triển khai retry phối hợp

1. **Vẽ topology** từ client tới Nginx, các backend và dependency; liệt kê mọi SDK/proxy/worker có retry ẩn.
2. **Lập bảng thao tác** theo HTTP method, tác dụng phụ, khả năng replay body và idempotency.
3. **Quy định tầng sở hữu retry**, ngoại lệ failover nhanh và giới hạn attempts chung.
4. **Đặt deadline tổng** ở client và giới hạn timeout ở các hop; tránh một hop chờ lâu hơn toàn bộ SLA.
5. **Chọn lỗi có thể retry**, không gộp tất cả 4xx/5xx vào cùng một quy tắc.
6. **Cấu hình exponential backoff với jitter** và tôn trọng Retry-After khi phù hợp.
7. **Dùng idempotency key/transaction** với POST/PATCH có tác dụng phụ và định nghĩa xử lý kết quả mơ hồ.
8. **Giới hạn retry traffic**, queue/concurrency, rate limiting và khả năng load shedding khi quá tải.
9. **Bảo đảm backend tương đương** nếu Nginx failover, xét dữ liệu và phiên.
10. **Đánh giá request buffering** và tình trạng body đã được gửi khi tính khả năng retry.
11. **Gắn request/trace/operation ID** để phân biệt request gốc, retry và upstream attempts.
12. **Thử lỗi có kiểm soát**: connection refused, timeout, 503, 429, client cancel và kết quả commit mơ hồ trên môi trường test.
13. **Theo dõi sau triển khai**: retry rate, amplification factor, success after retry, p99, saturation và số thao tác trùng.
14. **Chuẩn bị rollback** nếu tăng latency, số lần gọi DB hoặc lỗi phụ thuộc vào cấu hình mới.

Khi vận hành nhiều backend, tăng số máy có thể giúp công suất, nhưng **không giải quyết bản chất retry storm** nếu các tầng tiếp tục nhân attempts tới cùng một database hoặc dịch vụ chung.

## 18. Bài tập suy luận và thực hành

### Tình huống A — Tính hệ số khuếch đại

Một client thực hiện tối đa **4 HTTP attempts**, Nginx cho phép tối đa **2 upstream attempts**, backend thử dependency tối đa **3 attempts**. Hãy tính số lần dependency có thể được gọi trong trường hợp xấu nhất và phân biệt với số thao tác nghiệp vụ gốc.

**Gợi ý:** 4 × 2 × 3 = **24 dependency attempts** từ một thao tác người dùng, nếu mọi nhánh đều đi hết tới dependency. Đây là trần lý thuyết của mô hình, không phải số chắc chắn xảy ra.

### Tình huống B — POST tạo đơn đã commit nhưng trả 504

Backend commit đơn hàng nhưng client chỉ thấy 504. Người dùng nhấn lại nút, SDK cũng tự retry. Hãy thiết kế **Idempotency-Key**, quy tắc xử lý payload khác cùng khóa, transaction và API kiểm tra trạng thái. Vì sao việc tắt retry ở Nginx không đủ nếu client vẫn gửi lại?

### Tình huống C — GET giữa hai backend

GET /api/catalog có hai backend tương đương. Backend A từ chối kết nối, B khỏe. Cần chọn **proxy_next_upstream** flags và **proxy_next_upstream_tries**, phân biệt một retry nhanh với ba lớp retry độc lập. Nêu những metric kiểm tra hiệu quả.

### Tình huống D — Database chung quá tải

Hai backend A/B dùng chung một DB đang cạn pool. Nginx chuyển từ A sang B khi A timeout, nhưng B cũng chờ DB. Điều gì xảy ra nếu client retry ngay không backoff? Trong trường hợp này, tăng weight của B có giúp không? Hãy đề xuất load shedding, giới hạn concurrency và giảm số attempt.

### Tình huống E — Retry-After vượt deadline

Client còn 1.000 ms trước deadline nhưng server trả **429 Retry-After: 5**. Client nên thử lại ngay, đợi năm giây hay trả lỗi có kiểm soát cho người dùng? Giải thích quan hệ giữa Retry-After và deadline.

### Tình huống F — Upload streaming

Ứng dụng nhận upload 200 MiB, Nginx đặt **proxy_request_buffering off**, kết nối upstream lỗi sau khi backend nhận 150 MiB. Vì sao Nginx không thể tự phát lại toàn bộ request an toàn? Thiết kế một cơ chế chunk/offset/checksum cho client phục hồi.

### Tình huống G — Đọc Nginx log

Một dòng log có:

~~~text
status=200
upstream_addr="10.0.1.11:8080, 10.0.1.12:8080"
upstream_status="503, 200"
~~~

Request từ client đã đi qua bao nhiêu upstream attempts? Backend nào trả 503? Vì sao chỉ giám sát status 200 từ client sẽ che một vấn đề khả dụng của A?

### Tình huống H — Thực hành lab

Chạy lab phần 15: quan sát những request được Nginx thử sang B sau khi A trả 503. Đổi **proxy_next_upstream_tries 2** thành **1** rồi so sánh. Kiểm tra HTTP status, upstream status, upstream addr, và nhớ rằng chỉ một số request được chọn A đầu tiên.

### Câu hỏi tự kiểm tra

1. Vì sao retry ở ba tầng có thể tạo hệ số nhân thay vì chỉ tăng thêm vài request?
2. Phân biệt **attempt** với **retry**, và ý nghĩa **proxy_next_upstream_tries 2**.
3. Ba loại ngân sách retry quan trọng là gì?
4. Khi nào lỗi 502/503/504 có thể được retry, và khi nào không?
5. Vì sao 429 và Retry-After không đồng nghĩa client phải retry ngay?
6. Exponential backoff và jitter giải quyết vấn đề gì của nhiều client cùng retry?
7. Tại sao timeout sau khi gửi POST không chứng minh giao dịch thất bại?
8. Idempotency key cần được lưu/quản lý thế nào nếu có nhiều backend?
9. **proxy_next_upstream** có thể chuyển peer sau khi Nginx đã trả một phần response tới client không?
10. Cờ **non_idempotent** có thể tạo rủi ro gì?
11. **proxy_request_buffering off** ảnh hưởng khả năng chuyển peer khi body đang được gửi như thế nào?
12. **max_fails/fail_timeout** có thay thế health check nghiệp vụ không?
13. Circuit breaker và load shedding khác với retry thêm ở điểm nào?
14. Làm thế nào dùng **$upstream_status**, **$upstream_addr** và **$request_id** để nhận diện retry của Nginx?
15. Vì sao **$request_id** không tự nối được nhiều lần client retry của một thao tác?
16. HTTP GET an toàn về ngữ nghĩa có bảo đảm retry không làm quá tải backend không?
17. Nếu một backend khác cũng dùng chung DB đang lỗi, failover HTTP có thể làm tình hình xấu hơn thế nào?
18. Khi bảo vệ API thanh toán, tại sao cần cả giới hạn retry lẫn idempotency?

**Kết luận:** retry là công cụ nâng khả dụng **khi lỗi thoáng qua và thao tác có thể lặp an toàn**, nhưng cũng là nguồn khuếch đại lưu lượng khi client, Nginx và ứng dụng cùng thử lại không giới hạn. Đối với reverse proxy Nginx, hãy hiểu chính xác **proxy_next_upstream**, **tries**, **timeout**, thời điểm request/body đã được gửi và trạng thái backend; phối hợp với **deadline, backoff có jitter, Retry-After, idempotency, circuit breaker/load shedding và metrics xuyên tầng**. Mục tiêu không phải che mọi lỗi bằng nhiều attempts, mà là **giúp nhiều yêu cầu hoàn tất hơn trong giới hạn tài nguyên và giữ tính đúng đắn của dữ liệu**.
