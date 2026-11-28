# Phân biệt 500, 502 và 504 theo nơi phát sinh lỗi và thời gian chờ

> **Chương:** Mã trạng thái HTTP và metadata của phản hồi  
> **Học phần:** `INTEGRATION_API_FUNDAMENTALS`

## Mục tiêu học tập

Một ứng dụng gọi API tạo vận đơn và nhận `500 Internal Server Error`. Một lần khác, cùng endpoint lại trả `502 Bad Gateway` hoặc `504 Gateway Timeout`. Cả ba đều thuộc nhóm **5xx** và đều cho biết phía cung cấp không hoàn thành cuộc trao đổi như mong muốn, nhưng chúng **không mô tả cùng nguyên nhân**. Sự khác nhau nằm ở **vai trò của thành phần phát phản hồi**, **điểm thất bại trong chuỗi gọi** và đặc biệt là **việc gateway có nhận được phản hồi upstream đúng hạn và hợp lệ hay không**.

Trong kiến trúc tích hợp, request thường đi qua client, reverse proxy, API gateway, load balancer, service nghiệp vụ, database và dịch vụ phụ thuộc. Nếu thiếu mô hình về ranh giới này, nhóm phát triển có thể sửa sai nơi, cấu hình timeout không hiệu quả hoặc retry lệnh tạo tài nguyên làm phát sinh thao tác trùng.

Bài học thuộc `INTEGRATION_API_FUNDAMENTALS`, với mục tiêu thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**. Do đó cần hiểu không chỉ status code mà cả request–response, metadata, lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích.

Sau bài này, bạn có thể:

1. Giải thích ngữ nghĩa chuẩn của `500`, `502` và `504`, tránh đánh đồng ba mã lỗi.
2. Phân biệt **server xử lý lỗi nội bộ** với **gateway/proxy gặp vấn đề khi giao tiếp upstream**.
3. Tách **timeout ở client**, **timeout ở gateway** và **timeout trong service/downstream**.
4. Đọc các bằng chứng như request ID, trace, mã phản hồi từng hop, thời gian xử lý và log để khoanh vùng lỗi.
5. Thiết kế error response, phân loại retry và idempotency an toàn khi kết quả nghiệp vụ chưa rõ.
6. Viết bài kiểm thử tái hiện đúng ba loại lỗi mà không gắn cứng vào một sản phẩm gateway.

## 1. Ba mã lỗi trong một bảng

| HTTP status | Tên | Ngữ nghĩa cốt lõi | Thành phần thường trả |
| --- | --- | --- | --- |
| **500** | **Internal Server Error** | Server gặp một điều kiện không dự kiến khiến nó không thể hoàn thành yêu cầu. | Service ứng dụng **hoặc bất kỳ server nào** đang xử lý request, kể cả proxy/gateway khi chính nó có lỗi nội bộ. |
| **502** | **Bad Gateway** | Server đang đóng vai trò gateway/proxy nhận **phản hồi không hợp lệ** từ upstream khi cố hoàn thành yêu cầu. | Gateway, reverse proxy hoặc một proxy trung gian. |
| **504** | **Gateway Timeout** | Server đang đóng vai trò gateway/proxy **không nhận được phản hồi kịp thời** từ upstream cần thiết để hoàn thành yêu cầu. | Gateway, reverse proxy hoặc một proxy trung gian. |

Điểm mấu chốt:

- **500** nói về một lỗi **ở chính server đang xử lý**, không yêu cầu server đó là service cuối.
- **502** nhấn mạnh lỗi **phản hồi từ upstream** qua một thành phần ở vai trò gateway/proxy.
- **504** nhấn mạnh **vượt thời hạn chờ upstream** do gateway/proxy áp dụng.

Đây là cách phân biệt theo **ngữ nghĩa giao thức**. Trong thực tế, từng proxy có thể ánh xạ lỗi như kết nối upstream bị từ chối, reset hoặc bắt tay TLS thất bại thành `502` theo chính sách sản phẩm. Không nên kết luận chính xác loại lỗi cấp thấp chỉ bằng status code.

### 1.1. 500 không có nghĩa “chắc chắn do code nghiệp vụ”

Một service có thể trả 500 khi gặp ngoại lệ không được xử lý. Nhưng một gateway cũng có thể trả 500 khi lỗi ở module xử lý hoặc cấu hình nội bộ của chính gateway. Do đó, **500 không đủ để xác định chủ sở hữu sự cố** nếu không biết thành phần nào phát response.

### 1.2. 502 không có nghĩa “upstream chắc chắn trả HTTP 502”

Gateway có thể **tự tạo 502** khi upstream gửi phản hồi HTTP không hợp lệ, đóng kết nối bất thường hoặc không thể thiết lập liên lạc theo quy ước triển khai. Lúc ấy upstream thậm chí **chưa từng phát HTTP response**. Cần kiểm tra log của gateway: có nhận response từ upstream không, bị lỗi kết nối hay bị lỗi parse?

### 1.3. 504 không có nghĩa “server chắc chắn chưa xử lý”

Gateway trả 504 vì không nhận được phản hồi upstream **trong hạn của gateway**. Upstream có thể chưa nhận request, đang tính toán, đang chờ DB, đã hoàn tất ghi dữ liệu nhưng response chậm, hoặc đã gửi response mà một chặng nào đó bị trễ. **Không thể suy ra trạng thái nghiệp vụ từ 504**.

## 2. Đặt ba mã vào sơ đồ đường đi request–response

Một kiến trúc giả định để tạo vận đơn:

```mermaid
flowchart LR
    C[Client bán hàng] -->|HTTPS request| G[API Gateway]
    G -->|HTTP request| S[Shipping Service]
    S -->|Query / commit| D[(Database)]
    S -->|HTTP request| P[Carrier Provider API]
    D --> S
    P --> S
    S -->|HTTP response| G
    G -->|HTTP response| C
```

Các thành phần có thể gặp lỗi theo nhiều cách:

- **Client → Gateway:** DNS thất bại, TLS không thiết lập, kết nối bị reset. Client có thể **không nhận được HTTP status nào**.
- **Gateway xử lý nội bộ:** chính gateway có lỗi bất ngờ. Nó có thể phát **500**.
- **Gateway → Shipping Service:** upstream trả dữ liệu phản hồi lỗi định dạng, reset hoặc từ chối kết nối. Gateway có thể phát **502**.
- **Gateway → Shipping Service:** chờ upstream quá ngưỡng timeout mà không có phản hồi thích hợp. Gateway có thể phát **504**.
- **Shipping Service xử lý nghiệp vụ:** ngoại lệ không được xử lý. Service có thể phát **500**, gateway chuyển nguyên status hoặc bao bọc theo cấu hình.
- **Shipping Service → Carrier Provider API:** chính shipping service cũng là **client** của một upstream khác; lỗi bên carrier có thể được shipping service xử lý và ánh xạ thành status của API công khai.

**Vai trò “upstream” là tương đối theo chặng.** Với gateway, shipping service là upstream; với shipping service khi gọi nhà vận chuyển thứ ba, provider là downstream/upstream của lời gọi HTTP mà service thực hiện. Không có một “upstream duy nhất” cho toàn bộ kiến trúc.

### 2.1. Hai gateway lồng nhau: status 502/504 đến từ đâu?

```text
Client → CDN/Edge Proxy → API Gateway → Application → Database
```

Nếu API gateway mất phản hồi từ application và trả 504, edge proxy có thể **chuyển 504** đến client. Nhưng nếu edge proxy không nhận được phản hồi hợp lệ từ API gateway, chính edge có thể tự tạo 502 hoặc 504. Client thấy một mã ở mép ngoài **không biết chắc tầng nào tạo mã đó**.

Cần dấu vết theo từng hop: mã HTTP trả cho client, mã upstream nếu có, duration, nguyên nhân lỗi và request/trace ID được truyền qua các thành phần đáng tin cậy.

## 3. HTTP 500: lỗi nội bộ của server xử lý

### 3.1. Tình huống điển hình

Service nhận `POST /v1/shipments`, đã xác thực và parse JSON nhưng một thành phần nội bộ ném ngoại lệ không dự kiến khi xây response. Server trả:

```http
HTTP/1.1 500 Internal Server Error
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c9b1

{
  "type": "https://api.example.test/problems/internal-error",
  "title": "Internal server error",
  "status": 500,
  "code": "INTERNAL_ERROR",
  "requestId": "req-c9b1"
}
```

Đây là **schema minh họa**, sử dụng dạng Problem Details; `code` và `requestId` là trường mở rộng do API định nghĩa. Không gửi stack trace, SQL, tên máy chủ nội bộ hoặc token trong body lỗi.

### 3.2. Những nguyên nhân thường gặp

- Ngoại lệ chưa được xử lý trong mã ứng dụng.
- Lỗi cấu hình hoặc dependency nội bộ dẫn đến tình trạng không dự kiến.
- Lỗi xử lý một cấu trúc dữ liệu mà server đã cam kết hỗ trợ.
- Lỗi kết nối DB bị service xử lý như một lỗi nội bộ không thể đáp ứng yêu cầu.
- Lỗi serialize representation trả về sau khi logic nghiệp vụ đã chạy.

**500 chỉ nói về kết quả HTTP**, không chỉ ra nguyên nhân cụ thể. Một service trưởng thành có thể chuyển lỗi DB tạm thời thành `503 Service Unavailable` hoặc lỗi được quản trị khác nếu ngữ nghĩa phù hợp; không phải mọi ngoại lệ đều bắt buộc trả 500.

### 3.3. 500 có thể xảy ra sau khi ghi dữ liệu

Ví dụ:

```text
T0  Service nhận POST tạo vận đơn.
T1  Service ghi dữ liệu vận đơn và commit DB thành công.
T2  Service gặp lỗi khi dựng trường mở rộng trong response.
T3  Service trả 500 Internal Server Error.
```

Client thấy 500 **nhưng vận đơn có thể đã được tạo**. Nếu client lập tức gửi POST mới với mã ý định khác, hệ thống có nguy cơ tạo trùng. Cần tra cứu theo định danh nghiệp vụ ổn định hoặc retry với cùng khóa idempotency khi provider hỗ trợ.

**Kết luận:** 500 không tự chứng minh rollback, cũng không tự chứng minh thành công. Phải tìm bằng chứng về transaction và trạng thái nghiệp vụ.

## 4. HTTP 502: gateway không nhận được phản hồi upstream hợp lệ

Một reverse proxy nhận request hợp lệ từ client rồi chuyển tới một upstream, nhưng không thể nhận được một phản hồi hợp lệ theo kỳ vọng của mình.

### 4.1. Ví dụ response

```http
HTTP/1.1 502 Bad Gateway
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c9b2

{
  "type": "https://api.example.test/problems/upstream-response-error",
  "title": "Upstream response error",
  "status": 502,
  "code": "UPSTREAM_BAD_RESPONSE",
  "requestId": "req-c9b2"
}
```

Đây là phản hồi **do gateway phát theo ví dụ**, không phải chuỗi lỗi gốc chắc chắn đã được upstream gửi. Gateway nên log lỗi kỹ thuật chi tiết ở nơi có kiểm soát; client nhận thông điệp chung có thể hành động.

### 4.2. Các tình huống dẫn tới 502 trong triển khai thực tế

| Tình huống ở chặng Gateway → Upstream | Khả năng phản hồi từ gateway | Cần xác minh |
| --- | --- | --- |
| Upstream gửi status line/header không hợp lệ theo giao thức mà gateway đang dùng. | `502` phù hợp với ngữ nghĩa Bad Gateway. | Gateway parse tới đâu, protocol mismatch, header nào gây lỗi? |
| Upstream đóng kết nối hoặc reset trước khi cung cấp response hợp lệ. | Nhiều proxy ánh xạ thành `502`. | Upstream crash, kết nối bị đóng, restart, lỗi mạng hay proxy policy? |
| Gateway không mở được kết nối tới upstream vì connection refused. | Nhiều sản phẩm trả `502`; cách ánh xạ phụ thuộc cấu hình. | Service có lắng nghe đúng cổng? target có khỏe? |
| TLS handshake giữa gateway và upstream thất bại. | Có thể được ánh xạ thành `502` hoặc lỗi riêng của proxy. | Trust store, SNI, certificate, TLS configuration. |
| Upstream trả response vi phạm giới hạn/protocol gateway. | Có thể thành `502` hoặc status do gateway lựa chọn. | Kích thước header, protocol, cấu hình giới hạn. |
| Upstream **thực sự trả một HTTP 500 hợp lệ**. | Gateway thường chuyển `500`, không nhất thiết đổi thành `502`. | Có policy rewrite/intercept status hay không? |

Không kết luận “502 = API đã trả HTTP lỗi 502” khi chưa biết gateway là bên tạo response. Nếu service đã trả 500 hợp lệ, việc gateway tự đổi thành 502 không phải quy tắc bắt buộc của HTTP và cần được kiểm tra theo cấu hình.

### 4.3. Phân biệt 502 với lỗi xác thực

Nếu client thiếu token và **gateway có thể đọc/kiểm tra request bình thường**, status thích hợp thường là `401` hoặc `403` theo chính sách, **không phải 502**. Nếu gateway không nói chuyện được với dịch vụ xác thực bên ngoài vì lỗi kết nối, chuyện đó có thể tạo lỗi phía server/gateway, tùy kiến trúc. Muốn biết nguyên nhân cần log từng dependency chứ không chỉ đọc status cuối.

## 5. HTTP 504: gateway chờ upstream quá thời hạn

### 5.1. Ngữ nghĩa của timeout ở chặng gateway

Giả sử API gateway đặt ngưỡng chờ phản hồi từ shipping service là **3 giây**. Shipping service đang chờ DB hoặc provider bên ngoài trong **7 giây**. Nếu gateway không nhận được phản hồi kịp thời theo cấu hình, nó có thể trả:

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-c9b3

{
  "type": "https://api.example.test/problems/upstream-timeout",
  "title": "Upstream did not respond in time",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req-c9b3"
}
```

Ngưỡng 3 và 7 giây trên **chỉ dùng minh họa**, không phải con số khuyến nghị. Gateway có thể có nhiều loại timeout (connect, read/response header, idle, toàn bộ cuộc trao đổi), và mỗi sản phẩm định nghĩa khác nhau. Phải biết **timeout nào đã hết**, không chỉ biết 504.

### 5.2. Upstream có thể tiếp tục chạy sau 504

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant S as Shipping Service
    participant D as Database
    C->>G: POST /v1/shipments
    G->>S: Chuyển request
    S->>D: Xử lý tạo vận đơn
    Note over G,S: Gateway chờ tối đa 3 giây
    G-->>C: 504 Gateway Timeout
    Note over S,D: Service có thể vẫn tiếp tục xử lý
    D-->>S: Commit thành công ở giây thứ 5
    S--xG: Response đến muộn / kết nối đã đóng
```

Nếu client nhận 504, **không được suy luận rằng DB chưa commit hoặc job đã dừng**. Ngay cả khi gateway đóng kết nối, việc dừng xử lý phía service còn tùy khả năng hủy, transaction, runtime và phần công việc đã hoàn tất.

### 5.3. 504 không đồng nghĩa mọi loại timeout

Các trường hợp cần phân biệt:

- **Client total timeout**: client ngừng chờ trước khi có HTTP response; thường là **transport/client exception**, **không tự có status 504**.
- **Gateway upstream timeout**: gateway là bên chờ upstream quá hạn và **có thể phát HTTP 504**.
- **Service gọi DB quá hạn**: service có thể bắt timeout và trả 500, 503, lỗi nghiệp vụ riêng hoặc response được thiết kế. **Không tự trở thành 504** nếu service không đóng vai trò gateway theo ngữ nghĩa và không chọn cách ánh xạ phù hợp.
- **Timeout khi đọc request từ client**: server không nhận đủ request trong hạn có thể trả `408 Request Timeout` theo ngữ nghĩa HTTP; khác với gateway chờ upstream.
- **Kết nối bị đóng không có response**: client chỉ nhận lỗi kết nối/EOF, không có HTTP status nào cả.

## 6. So sánh nguyên nhân theo dấu hiệu quan sát

| Dấu hiệu | 500 | 502 | 504 |
| --- | --- | --- | --- |
| Thành phần tạo response điển hình | Service hoặc server đang xử lý request có lỗi nội bộ. | Gateway/proxy gặp phản hồi upstream không hợp lệ. | Gateway/proxy chờ upstream quá hạn. |
| Có bắt buộc upstream gửi HTTP response hợp lệ không? | Không liên quan; 500 do chính server đang xử lý trả. | **Không**: có thể upstream không gửi được response hợp lệ. | **Không**: gateway thiếu phản hồi đúng hạn. |
| Có thể xảy ra trước khi service nghiệp vụ chạy? | Có, nếu lỗi ở gateway. | Có, ví dụ không kết nối được upstream. | Có, ví dụ chờ kết nối/đáp ứng trong hạ tầng. |
| Có thể xảy ra sau khi DB đã commit? | Có. | Có. | Có. |
| Có chứng minh request bị rollback? | **Không.** | **Không.** | **Không.** |
| Có tự chứng minh cần retry? | **Không.** | **Không.** | **Không.** |
| Dấu hiệu kỹ thuật cần tìm | Exception/transaction status tại server phát 500. | Upstream parse/connection/TLS/reset/protocol error ở proxy. | Timeout nào, thời gian gateway chờ và trạng thái upstream. |
| Hướng khắc phục | Sửa lỗi nội bộ hoặc dependency gây 500; thiết kế error handling. | Sửa đường kết nối/protocol/khả năng phục vụ của upstream. | Giảm độ trễ, kiểm tra dependency, điều chỉnh ngân sách timeout/thiết kế bất đồng bộ. |

### 6.1. Hai câu hỏi quan trọng hơn “mã nào?”

1. **Ai tạo response cuối?** Ứng dụng, gateway, CDN, reverse proxy hay một service trung gian?
2. **Tầng đó gặp lỗi gì?** Ngoại lệ nội bộ, upstream trả sai định dạng, đứt kết nối hay chờ quá hạn?

Một response chỉ có `HTTP/1.1 504 Gateway Timeout` chưa đủ để trả lời hai câu hỏi trên; phải kết hợp log/trace/metric và hạ tầng.

## 7. Ranh giới timeout từ client tới database

Cùng một request có thể đi qua nhiều đồng hồ chờ độc lập:

```mermaid
flowchart TD
    C[Client: total deadline 8s] --> G[Gateway: upstream response timeout 3s]
    G --> S[Service: deadline xử lý 5s]
    S --> DB[DB query timeout 2s]
    S --> P[Provider HTTP timeout 4s]
    G --> R[HTTP 504 nếu vượt ngưỡng gateway theo cấu hình]
```

Các số trên là **minh họa**. Chú ý: gateway chỉ chờ 3 giây, còn service có thể chờ provider 4 giây hoặc có tổng deadline 5 giây. Vì vậy, gateway có khả năng hết hạn trước khi service kịp trả kết quả.

### 7.1. Ngân sách thời gian đầu cuối

Có thể mô hình hóa tổng thời gian yêu cầu theo các chặng:

\[
T_{\text{client-observed}}
\approx T_{\text{connect}}+
T_{\text{gateway}}+
T_{\text{queue}}+
T_{\text{service}}+
T_{\text{return}}
\]

Đây là sơ đồ tư duy, **không phải phép cộng mọi metric được ghi ở các tầng** vì nhiều khoảng đo có thể lồng nhau hoặc chạy song song. Với hệ thống dùng connection pooling, thời gian kết nối cũng không xuất hiện ở mọi request.

Khi thiết kế:

- Chọn **deadline đầu cuối** theo kỳ vọng người dùng/consumer.
- Phân bổ thời gian cho các hop và chừa biên cho mạng, gateway, serialize/deserialize.
- Tránh đặt gateway timeout **ngắn hơn quá mức** so với thời gian xử lý được API cam kết cho request đồng bộ.
- Tránh giải pháp duy nhất là tăng mọi timeout; cần phân tích tắc nghẽn, giới hạn tài nguyên, số hop và khả năng chuyển sang `202 Accepted` bất đồng bộ.
- Kiểm soát retry ở nhiều tầng để không nhân bội lưu lượng khi upstream đang chậm.

### 7.2. Cùng một tác vụ chậm, mã lỗi có thể khác

| Hành trình | Khả năng client quan sát | Lý do |
| --- | --- | --- |
| Client hết hạn sau 2s; gateway chờ 5s; service cần 4s. | Lỗi timeout ở client, **không nhất thiết có HTTP response**. | Client dừng chờ trước gateway. |
| Client chờ 8s; gateway chờ 3s; service cần 5s. | Gateway có thể trả **504**. | Gateway hết thời gian chờ upstream. |
| Gateway chờ 8s; service đặt query timeout 2s rồi ném exception chưa được xử lý. | Có thể thấy **500**. | Lỗi nội bộ khi service không xử lý được query timeout. |
| Gateway không mở được kết nối tới service do kết nối bị từ chối. | Nhiều gateway trả **502**. | Lỗi giao tiếp upstream; phụ thuộc cách ánh xạ của proxy. |
| Service trả HTTP 503 hợp lệ sau khi phát hiện quá tải. | Gateway thường chuyển **503**. | Upstream đã tạo một response hợp lệ, không phải gateway timeout. |

Kết quả phụ thuộc **thời hạn và thứ tự xảy ra**. Không gán 500/502/504 dựa trên một câu chung chung “request chậm”.

## 8. Phân biệt 500, 502, 504 với những mã lân cận

| Mã / kết quả | Tên hoặc đặc điểm | Khác biệt trọng tâm |
| --- | --- | --- |
| **500** | Internal Server Error | Server gặp lỗi nội bộ bất ngờ. |
| **502** | Bad Gateway | Gateway/proxy gặp upstream response không hợp lệ. |
| **503** | Service Unavailable | Dịch vụ tạm không thể xử lý, ví dụ quá tải hoặc bảo trì; có thể kèm `Retry-After`. |
| **504** | Gateway Timeout | Gateway/proxy không nhận kịp response từ upstream. |
| **408** | Request Timeout | Server không nhận được request hoàn chỉnh trong thời hạn nó sẵn sàng chờ theo HTTP. |
| **429** | Too Many Requests | Client đã vượt giới hạn tần suất theo chính sách; có thể kèm `Retry-After`. |
| **4xx khác** | Lỗi phía yêu cầu như 400, 401, 403, 409, 422. | Thường cần sửa request, quyền hoặc trạng thái; không retry y nguyên một cách mù quáng. |
| **Không có HTTP response** | DNS/TLS/connect/EOF/client timeout. | **Không thể gán mã HTTP** nếu không nhận được response hợp lệ. |
| **499** hoặc **524** | Mã được một số sản phẩm sử dụng, **không phải status HTTP chuẩn chung**. | Cần đọc tài liệu sản phẩm và log; không giả định mọi gateway hỗ trợ. |

Ví dụ `499` thường được nhắc tới trong log của một số proxy để mô tả client đóng kết nối. Đây không phải một response status code tiêu chuẩn được mọi client nhìn thấy. Với các mã nhà cung cấp, phải nêu rõ nguồn phát và chính sách tương ứng.

### 8.1. Có nên trả 503 thay vì 500?

Nếu service chủ động biết mình **tạm thời không có khả năng** phục vụ vì bảo trì hoặc quá tải, `503 Service Unavailable` thường truyền đạt ý nghĩa tốt hơn một `500` chung. `Retry-After` có thể hướng dẫn client về thời gian thử lại khi hợp đồng cho phép. Nhưng **không phải mọi lỗi 500 đều nên đổi thành 503**; 500 vẫn có giá trị khi server gặp điều kiện không mong muốn.

### 8.2. Tại sao một HTTP 500 từ upstream không tự động là 502?

Gateway có thể nhận một response HTTP **hợp lệ về giao thức** với status 500 từ ứng dụng. Như vậy không phải tình huống “invalid upstream response” theo nghĩa 502. Gateway thường có thể chuyển status 500. Chỉ nếu policy riêng quyết định rewrite/bao bọc thì client có thể nhìn mã khác; khi điều tra cần log xác nhận.

## 9. Dùng metadata để xác định response do đâu tạo

Một API public nên giúp consumer và đội vận hành **liên kết lỗi với cuộc trao đổi** mà không tiết lộ kiến trúc nội bộ.

### 9.1. Các thông tin hữu ích

| Thông tin | Nó giúp gì? | Giới hạn |
| --- | --- | --- |
| **Request ID** | Tìm log của request ở gateway/service. | Phải thống nhất cách tạo, truyền và ghi; không chứng minh đã có tác dụng phụ hay chưa. |
| **Trace context** (ví dụ `traceparent`) | Liên kết các span qua gateway và service. | Cần mức tin cậy, sampling, trace propagation phù hợp; trace có thể thiếu. |
| **Timestamp** | Đối chiếu thời điểm bắt đầu/kết thúc. | Đồng hồ giữa máy có thể lệch; cần ghi rõ timezone và độ chính xác. |
| **Gateway downstream status** | Status trả cho client. | Không tự cho biết status/exception của upstream. |
| **Upstream status** | Proxy đã nhận HTTP status nào từ upstream, nếu có. | Có thể rỗng khi chưa nhận được response; tùy hệ thống ghi log. |
| **Upstream connect/response time** | Xác định lỗi kết nối hay chờ phản hồi. | Phải hiểu metric cụ thể của proxy; không mặc định mọi chỉ số cùng định nghĩa. |
| **Route/service target** | Xác định hop xử lý và người sở hữu. | Không nên đưa tên máy chủ riêng hoặc thông tin nhạy cảm tới client. |
| **Business request ID / idempotency key** | Đối soát thao tác nghiệp vụ giữa nhiều lần thử. | Khác request ID và trace ID; không nên log raw key nếu có thông tin nhạy cảm. |

Header `Server` hoặc `Via` đôi khi giúp nhận diện lớp trung gian, nhưng **không đáng tin như bằng chứng duy nhất**: chúng có thể bị ẩn, thay đổi, thêm hoặc bỏ theo hạ tầng. Một trace ID được client cung cấp cũng phải được xác minh/xử lý theo chính sách tin cậy trước khi đưa vào log.

### 9.2. Ví dụ error response có khả năng đối chiếu

```http
HTTP/1.1 504 Gateway Timeout
Content-Type: application/problem+json
Cache-Control: no-store
X-Request-Id: req-8245-03

{
  "type": "https://api.example.test/problems/gateway-timeout",
  "title": "The service did not respond in time",
  "status": 504,
  "code": "UPSTREAM_TIMEOUT",
  "requestId": "req-8245-03"
}
```

Các trường như `code` và `requestId` là **quy ước ứng dụng**, không phải tất cả đều là thành phần bắt buộc của HTTP hoặc Problem Details. Với client, nội dung lỗi cần giúp phân loại lỗi tạm thời và cung cấp mã hỗ trợ. Với vận hành, mã đó liên kết tới trace/log riêng của hệ thống.

**Không đưa** stack trace, câu SQL, credential, hostname nội bộ hoặc raw upstream response nhạy cảm vào body.

### 9.3. HTTP status và business status là hai tầng

`HTTP/1.1 202 Accepted` có thể đi cùng `processingStatus: "PENDING"`; `HTTP/1.1 200 OK` có thể trả `processingStatus: "FAILED"` khi client đang **truy vấn trạng thái** của một công việc đã thất bại. Không nhầm `200` của truy vấn với thành công của tác vụ gốc. Tương tự, `504` trong lần tạo yêu cầu không cho biết công việc sau đó có hoàn thành hay không.

## 10. Ba trace giả định và cách suy luận

### 10.1. Trace A: 500 do ứng dụng

```text
client     request_id=req-A, POST /v1/shipments
gateway    request_id=req-A, upstream_status=500, response_status=500
service    request_id=req-A, unhandled_exception=ResponseSerializationError
database   request_id=req-A, transaction=COMMITTED
```

**Diễn giải:** gateway đã nhận một HTTP 500 hợp lệ từ upstream và chuyển nó. Service báo lỗi khi serialize sau commit. Cần sửa lỗi ứng dụng và kiểm tra vận đơn đã tạo theo ID/khóa ý định; **không retry bằng một ý định mới**.

### 10.2. Trace B: 502 do gateway không nhận response hợp lệ

```text
client     request_id=req-B, POST /v1/shipments
gateway    request_id=req-B, upstream_status=none, response_status=502
gateway    upstream_error=connection_refused
service    no matching request log observed
```

**Diễn giải:** trong một triển khai có quy ước mapping như ví dụ, gateway không mở được kết nối upstream và tạo 502. Khả năng cao service chưa nhận request qua hop đó, nhưng **không được suy ra mọi lần thử khác đều chưa xử lý**. Kiểm tra discovery, host/port, health, deployment, restart, connection pool.

`upstream_status=none` và `upstream_error` là **ví dụ tên trường log**, không có một tên trường chung cho mọi proxy.

### 10.3. Trace C: 504 trong khi service vẫn chạy

```text
client     request_id=req-C, POST /v1/shipments, received_status=504
gateway    request_id=req-C, response_status=504, upstream_wait=3.0s
service    request_id=req-C, processing_started=10:00:00
database   request_id=req-C, commit_success=10:00:05
service    request_id=req-C, finished=10:00:05.3
```

**Diễn giải:** gateway hết thời gian chờ trước khi service hoàn tất. Nếu provider hỗ trợ idempotency và tra cứu theo ý định, client nên kiểm tra kết quả trước khi quyết định gửi lại. Không dùng response 504 để kết luận không có tác dụng phụ.

### 10.4. Trường hợp không có trace không phải bằng chứng không xử lý

Log/trace có thể bị sampling, mất, chậm cập nhật hoặc ở hệ thống khác. “Không thấy request ID trong log” không tự chứng minh service chưa nhận. Kết luận kỹ thuật cần kết hợp hạ tầng, hệ thống ghi nhận nghiệp vụ, audit và phạm vi quan sát của log.

## 11. Chọn retry dựa trên thao tác, không chỉ dựa trên 5xx

Một sai lầm lớn là viết logic: “Nếu status >= 500 thì gửi lại ngay”. Với request chỉ đọc dữ liệu, retry có thể ít rủi ro hơn. Với request tạo đơn, thu tiền, giữ hàng hoặc tạo vận đơn, **retry có thể lặp lại tác dụng phụ** nếu provider không hỗ trợ nhận diện cùng ý định.

### 11.1. Ma trận quyết định retry

| Loại request | Khi gặp 500/502/504 | Điều kiện để retry |
| --- | --- | --- |
| **GET tra cứu** | Có thể thử lại có giới hạn khi lỗi tạm thời. | Áp deadline, backoff, jitter và không gây quá tải. |
| **HEAD** | Tương tự GET ở mức ngữ nghĩa an toàn. | Có giới hạn, quan sát tỷ lệ lỗi. |
| **PUT / DELETE** | Phương thức idempotent theo HTTP, nhưng vẫn phải hiểu hợp đồng và trạng thái cạnh tranh. | Chỉ retry khi phù hợp với business semantics, condition/ETag và ngân sách thời gian. |
| **POST tạo tài nguyên** | Không nên tự retry mù quáng. | Cần khóa idempotency, request ID nghiệp vụ ổn định hoặc đường tra cứu/đối soát. |
| **POST thu tiền** | Rủi ro tác dụng phụ cao. | Cần bảo đảm idempotency/đối soát của provider, chính sách hạch toán và xác nhận trạng thái cuối. |
| **PATCH** | Không mặc nhiên idempotent. | Cần biết thay đổi có thể lặp an toàn không; cân nhắc If-Match và cơ chế chống trùng. |

`500`, `502` và `504` là **tín hiệu lỗi phía server/gateway**, không phải chỉ thị chắc chắn “hãy retry”. Có những sự cố kéo dài mà retry sẽ làm tăng tải và gây thêm lỗi.

### 11.2. Ví dụ tạo vận đơn với khóa idempotency

```http
POST /v1/shipment-requests HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: ship-order-8245-attempt-1

{
  "shipmentRequestId": "shipreq-8245-1",
  "orderId": "ord_8245",
  "packageWeightGrams": 850
}
```

Nếu request này gặp 504, client nên:

1. **Không tự tạo mã ý định/khóa mới** chỉ vì response lỗi.
2. Ghi nhận `shipmentRequestId` và trạng thái “chưa biết kết quả”.
3. Dùng API tra cứu kết quả theo ID nếu provider hỗ trợ.
4. Nếu hợp đồng cho phép, gửi lại **cùng ý định và cùng idempotency key** với backoff/giới hạn thích hợp.
5. Đưa vào đối soát/vận hành khi vượt hạn mà vẫn không biết kết quả.

Khóa idempotency có **phạm vi, thời hạn lưu và cách đối chiếu payload** do provider quy định. Nếu quá thời hạn này, gửi lại có thể không còn được coi là cùng yêu cầu. Vì vậy không thể chỉ giữ một chuỗi khóa rồi kết luận retry luôn an toàn.

### 11.3. Timeout và cancellation không đồng nghĩa rollback

Khi client hủy kết nối hoặc gateway trả 504, upstream có thể không tự dừng. Tùy runtime, một lời gọi xuống DB hoặc provider có thể tiếp tục và commit. Nếu nghiệp vụ cần hủy thật sự, cần API hủy hoặc cơ chế bù trừ được chốt, không dùng “disconnect” như một lệnh rollback.

## 12. Phản hồi lỗi và hợp đồng API nên cam kết những gì?

Ngoài mã HTTP, cần thỏa thuận:

| Khía cạnh | Cần công bố |
| --- | --- |
| **Schema lỗi** | `type`, `title`, `status`, mã lỗi ứng dụng ổn định, mã tương quan nếu có. |
| **Nguồn phát lỗi** | Có thể chỉ ra lỗi thuộc đường xử lý/gateway theo mức thông tin an toàn, không rò rỉ chi tiết nội bộ. |
| **Retry guidance** | Lỗi nào có thể retry, delay/backoff, điều kiện idempotency, giới hạn thời gian chờ. |
| **Tra cứu kết quả** | Với lệnh có tác dụng phụ, cách xác nhận server đã tiếp nhận/hoàn tất sau mất response. |
| **Timeout contract** | Hạn phản hồi đồng bộ, xử lý bất đồng bộ, điểm bắt đầu tính thời gian và ngoại lệ. |
| **Mã request / trace** | Cách lấy và cung cấp thông tin hỗ trợ khi có lỗi. |
| **Caching** | Tránh lưu lỗi nhạy cảm hoặc response không phù hợp bằng policy cache rõ ràng. |
| **Versioning** | Giữ tương thích khi thêm mã lỗi, thay message hoặc thay gateway. |

### 12.1. Có nên để lộ “server nào gây lỗi” cho consumer?

Không nhất thiết. Trả đủ thông tin để client biết cách xử lý và gửi ticket, nhưng **đừng công bố hostname nội bộ, IP riêng, tên DB, stack trace hay query bí mật**. Những chi tiết đó thuộc log/trace có kiểm soát, không phải hợp đồng công khai.

### 12.2. Không biến response lỗi thành một hợp đồng khó thay đổi

Nếu client phụ thuộc nguyên văn `detail: "Database xyz unavailable"` hoặc tên exception trong response, việc đổi DB sẽ gây hỏng tích hợp. Nên cung cấp **mã lỗi ứng dụng ổn định**, tên loại lỗi có ý nghĩa và trường liên kết tới tài liệu; nội dung thông báo người đọc có thể được chỉnh sửa hoặc bản địa hóa theo thiết kế.

## 13. Hiệu năng và vận hành: tìm đúng cổ chai

Nhận `504` thường khiến người quản trị muốn tăng timeout. Đó có thể là một biện pháp **khi nguyên nhân thực sự là deadline chưa phù hợp**, nhưng không phải cách sửa mặc định.

### 13.1. Các tín hiệu nên đo

| Metric / log | Tác dụng |
| --- | --- |
| **Tỷ lệ 500 theo service/route/version** | Phát hiện lỗi ứng dụng hoặc dependency không được xử lý đúng. |
| **Tỷ lệ 502 theo gateway/target** | Phát hiện upstream connection/protocol/health bất thường. |
| **Tỷ lệ 504 và upstream wait duration** | Phát hiện quá hạn gateway, đường xử lý chậm hoặc tắc nghẽn. |
| **Connection error / reset / TLS error** | Phân biệt 502 do lỗi đường kết nối với upstream trả response không hợp lệ. |
| **p95/p99 latency theo hop** | Biết request chậm ở gateway, service, DB hay API phụ thuộc. |
| **Số kết nối, queue depth, thread saturation** | Phát hiện tài nguyên cạn kiệt hoặc backlog. |
| **Số lần retry, retry amplification** | Phát hiện lỗi bị khuếch đại bởi SDK/gateway/service cùng retry. |
| **Idempotency hit / duplicate detection** | Xác nhận retry cùng ý định không tạo thêm tác dụng phụ. |
| **Business reconciliation mismatch** | Phát hiện request báo lỗi nhưng dữ liệu đã commit hoặc ngược lại. |

Không chỉ đo tổng `5xx`: phân tách theo **status, route, upstream target và tầng phát lỗi** mới giúp điều tra đúng.

### 13.2. Chuyển thao tác dài sang mô hình bất đồng bộ

Nếu tạo vận đơn thường mất hàng chục giây, một lựa chọn là:

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as Gateway
    participant S as Shipping API
    participant Q as Queue / Worker
    C->>G: POST /v1/shipment-requests
    G->>S: Chuyển request
    S->>Q: Lưu bền vững yêu cầu
    S-->>G: 202 Accepted + requestId
    G-->>C: 202 Accepted + statusUrl
    Q->>Q: Tạo vận đơn bất đồng bộ
    C->>G: GET /v1/shipment-requests/{id}
    G->>S: Truy vấn trạng thái
    S-->>G: SUCCEEDED + shipmentId
    G-->>C: 200 OK + kết quả cuối
```

Response đầu **202** cần được định nghĩa là đã tiếp nhận ở mức cụ thể, **không phải thành công nghiệp vụ cuối**. API trạng thái, lỗi cuối, idempotency và đối soát vẫn cần được thiết kế. Đổi sang bất đồng bộ giúp tách thời gian phản hồi HTTP khỏi thời gian thực hiện công việc, nhưng **không tự khắc phục** mọi sự cố của worker hoặc dependency.

### 13.3. Cần phân bổ ownership theo nơi phát lỗi

- **500 tại service:** nhóm sở hữu service kiểm tra exception, dữ liệu, deployment, DB và các dependency liên quan.
- **500 tại gateway:** nhóm gateway kiểm tra lỗi/config nội bộ của gateway.
- **502 tại gateway:** phối hợp gateway–service và hạ tầng mạng, TLS, service discovery, phiên bản giao thức.
- **504 tại gateway:** phối hợp timeout budget, độ trễ xử lý upstream, backlog, thời gian chờ DB/provider và kỳ vọng nghiệp vụ.
- **Client timeout không status:** kiểm tra đường mạng và deadline từ phía client trước khi khẳng định gateway đã trả lỗi.

Đây là **hướng khoanh vùng**, không phải quy tắc tự động đổ trách nhiệm: cùng một lỗi ứng dụng có thể biểu hiện thành 502 hoặc 504 nếu nó gây crash hoặc làm chậm upstream.

## 14. Bảo mật trong chẩn đoán 5xx

Khi hệ thống gặp lỗi, log và thông điệp lỗi thường mang dữ liệu nhạy cảm nếu thiết kế bất cẩn. Các yêu cầu nên có:

- **HTTPS/mTLS** hoặc bảo vệ truyền tải phù hợp giữa các hop; không tắt kiểm tra chứng thư để sửa 502 do TLS.
- Không ghi bearer token, API key, cookie, mật khẩu, raw thẻ thanh toán hoặc thông tin cá nhân ngoài mức cần thiết vào log.
- Phân quyền truy cập log/trace theo vai trò; có chính sách lưu giữ và xóa phù hợp.
- Không trả stack trace, đường dẫn nội bộ, SQL query hay địa chỉ private network trong body 500/502/504.
- Bảo vệ request ID/trace ID do client gửi khỏi spoofing hoặc lạm dụng; áp giới hạn độ dài/định dạng và quy tắc tin cậy.
- Giữ auth/authorization cho cả API trạng thái khi client cần đối soát kết quả sau lỗi.
- Không coi một header do proxy không tin cậy tự gửi là bằng chứng về danh tính nguồn.

**Đừng “sửa” 502 bằng cách bỏ TLS validation** hoặc **sửa” 504 bằng cách mở API không giới hạn**. Thay đổi bảo mật có thể gây rủi ro lớn hơn sự cố ban đầu.

## 15. Quy trình điều tra một request thất bại

Một quy trình thực tế gồm những bước sau.

### Bước 1 — Xác định client có nhận HTTP response không

- Có status line, header, body? Ghi lại status chính xác và request ID.
- Hay chỉ có DNS failure, TLS error, connection reset, socket timeout? Nếu không có HTTP response, **không gán 500/502/504**.
- Nếu có nhiều proxy, xác định mã ở ranh giới mà client nhận có thể do tầng nào tạo.

### Bước 2 — Xác định method và tác dụng phụ

- `GET`/`HEAD` thường chỉ đọc.
- `POST`, `PATCH`, `PUT`, `DELETE` có thể ảnh hưởng trạng thái; cần hiểu ngữ nghĩa và idempotency.
- Có ID nghiệp vụ, idempotency key và cách tra cứu trạng thái cuối không?

### Bước 3 — Liên kết gateway log và upstream log

Dùng request ID/trace ID để kiểm tra:

- Gateway đã chọn target nào?
- Có kết nối được upstream không?
- Có nhận response header/status hợp lệ không?
- Có timeout lúc connect, lúc chờ response, hay lúc stream body?
- Upstream ghi nhận request chưa; lỗi service/DB là gì?

### Bước 4 — Đối chiếu kết quả nghiệp vụ

Nếu thao tác có tác dụng phụ, kiểm tra **cùng ý định** đã tạo vận đơn, giữ hàng hay thu tiền hay chưa. Không kết luận rollback bằng mã 5xx. Với hệ thống có event/webhook, cần lưu ý kết quả có thể đến muộn sau response lỗi.

### Bước 5 — Chọn hướng xử lý có giới hạn

- Lỗi service: sửa bug, dữ liệu hoặc dependency.
- Lỗi gateway kết nối: sửa upstream health, discovery, TLS/protocol, pool.
- Lỗi timeout: giảm độ trễ, tối ưu query, kiểm soát tải, phân bổ deadline hoặc xử lý bất đồng bộ.
- Retry có backoff/giới hạn **chỉ khi an toàn theo hợp đồng**; với lệnh chưa rõ kết quả, ưu tiên tra cứu và idempotency.

### Bước 6 — Lưu bằng chứng và kiểm thử ngăn tái diễn

Ghi nhận status, thành phần tạo response, thời điểm, route, trace, nguyên nhân, tác dụng phụ đã xảy ra hay chưa, hành động khắc phục và tiêu chí kiểm thử. Một sự cố 504 không được coi đã giải quyết chỉ vì tăng timeout mà không đo hiệu năng hoặc kiểm chứng ảnh hưởng tới downstream.

## 16. Bài kiểm thử tái hiện đúng từng mã lỗi

Các tiêu chí dưới đây giả định có **test environment** và khả năng điều khiển service/gateway. Không tạo lỗi chủ động trên hệ thống production khi chưa có quy trình an toàn.

### AC-01 — Lỗi nội bộ service trả 500

```gherkin
Given test service có một nhánh giả lập lỗi nội bộ không dự kiến
And gateway có thể nhận response HTTP hợp lệ từ service
When client gọi endpoint của nhánh lỗi
Then client nhận HTTP 500 theo hợp đồng thử nghiệm
And hệ thống ghi requestId để truy vết lỗi service
And response không chứa stack trace hoặc dữ liệu nhạy cảm
```

Để phân biệt 500 do service với 500 do gateway, test phải kiểm tra **cả service log và gateway log**.

### AC-02 — Phản hồi upstream không hợp lệ dẫn đến 502

```gherkin
Given gateway được cấu hình gọi một test upstream
And test upstream phản hồi sai định dạng HTTP mà gateway không chấp nhận
When client gọi endpoint qua gateway
Then gateway trả 502 Bad Gateway theo cấu hình đã kiểm chứng
And log của gateway ghi nhận lỗi phản hồi upstream không hợp lệ
And client nhận error schema không lộ thông tin nội bộ
```

Có thể thử thêm trường hợp upstream từ chối kết nối, nhưng cần ghi rõ **gateway cụ thể ánh xạ lỗi đó thành status nào**, không áp đặt cho mọi sản phẩm.

### AC-03 — Upstream chậm hơn deadline gateway dẫn đến 504

```gherkin
Given gateway có upstream response timeout là T giây trong môi trường thử nghiệm
And test upstream cố ý trả response muộn hơn T theo cấu hình
And client chờ đủ lâu để nhận phản hồi của gateway
When client gọi endpoint qua gateway
Then gateway trả 504 Gateway Timeout
And metric/log xác nhận thời gian chờ upstream đã vượt T
And không suy luận trạng thái nghiệp vụ từ response 504 một mình
```

### AC-04 — Client timeout trước gateway không tự có 504

```gherkin
Given client deadline ngắn hơn thời gian gateway dự kiến chờ upstream
When client ngừng chờ trước khi có HTTP response
Then client ghi nhận lỗi timeout hoặc abort từ thư viện giao tiếp
And client không tự gán HTTP status 504 nếu không nhận status đó
And kết quả nghiệp vụ được xác định qua đường tra cứu hoặc đối soát nếu cần
```

### AC-05 — 504 không tạo vận đơn trùng

```gherkin
Given provider có hỗ trợ idempotency cho cùng một ý định tạo vận đơn
And provider đã ghi nhận yêu cầu nhưng gateway trả 504 trước khi client biết kết quả
When consumer gửi lại cùng ý định với idempotency key theo hợp đồng
Then provider không tạo vận đơn thứ hai cho cùng lần giao
And client có thể tra cứu kết quả theo định danh ổn định
```

### AC-06 — HTTP 500 hợp lệ từ upstream không bị nhầm là 502

```gherkin
Given upstream trả một HTTP response 500 hợp lệ
And gateway trong bài kiểm thử được cấu hình chuyển nguyên status
When client gọi endpoint qua gateway
Then client nhận HTTP 500
And gateway log ghi nhận upstream_status bằng 500
And không phân loại đây là malformed upstream response
```

### AC-07 — Lỗi gateway không làm lộ cấu hình nội bộ

```gherkin
Given gateway gặp lỗi upstream và tạo response 502 hoặc 504
When client nhận response lỗi
Then response có mã tương quan và thông tin lỗi theo hợp đồng
And không chứa private hostname, địa chỉ IP nội bộ, SQL hoặc access token
And log nội bộ được phân quyền vẫn có thông tin điều tra phù hợp
```

## 17. Bài thực hành: điều tra sự cố API cấp chứng chỉ

**Bối cảnh:** Một nền tảng học tập gọi dịch vụ cấp chứng chỉ qua gateway. Hệ thống lưu yêu cầu cấp chứng chỉ vào database, đưa việc sinh PDF vào hàng đợi, và trả mã theo dõi. Trong một đợt triển khai, có ba báo cáo:

- **Sự cố A:** API trả `500` gần như ngay lập tức cho một số payload có ký tự đặc biệt.
- **Sự cố B:** API trả `502` khi một nhóm service replica mới khởi động.
- **Sự cố C:** API trả `504` sau khoảng 3 giây khi có nhiều yêu cầu, nhưng một số chứng chỉ vẫn xuất hiện sau đó.

### Nhiệm vụ

1. Với từng sự cố, vẽ chuỗi client → gateway → service → DB/queue và đánh dấu **tầng có khả năng tạo response**.
2. Nêu tối thiểu ba giả thuyết kỹ thuật cho mỗi sự cố, **không khẳng định nguyên nhân chỉ từ status**.
3. Đề xuất log/metric/traces cần thu để xác minh hoặc loại trừ từng giả thuyết.
4. Phân biệt các trường hợp client không có HTTP response với trường hợp gateway trả HTTP 504.
5. Viết chính sách retry đối với `POST /v1/certificate-requests` có `Idempotency-Key`, xử lý mất response sau khi DB đã ghi yêu cầu.
6. Mô tả phương án tách thao tác lâu sang `202 Accepted` và `GET /v1/certificate-requests/{id}`, gồm trạng thái `PENDING`, `SUCCEEDED` và `FAILED`.
7. Đặt hai chỉ số đo tách biệt: độ trễ HTTP lần đầu và thời gian hoàn tất cấp chứng chỉ. Số liệu ngưỡng phải được chủ nghiệp vụ và đội vận hành chốt.

### 17.1. Gợi ý phân tích

| Sự cố | Hướng điều tra có thể bắt đầu | Cảnh báo về kết luận |
| --- | --- | --- |
| **A: 500 sớm** | Validation/encoding, lỗi parse hoặc serialize, exception tại service hay gateway, log request tương quan. | 500 không tự chứng minh payload của client sai; một payload hợp lệ có thể kích hoạt bug server. |
| **B: 502 lúc replica mới lên** | Readiness/health check, service discovery, cổng lắng nghe, kết nối bị từ chối, TLS/protocol mismatch. | Cần biết gateway có thực sự tạo 502, upstream đã nhận request chưa. |
| **C: 504 ở 3s** | Gateway upstream timeout, queue/backlog, query latency, provider chậm, service vẫn chạy sau timeout. | Có chứng chỉ xuất hiện muộn nghĩa là **không nên gửi ý định mới** để retry. |

Một thiết kế đáng tin sẽ có `issuanceRequestId` ổn định, idempotency theo **lần hoàn thành hợp lệ**, API tra cứu trạng thái và cơ chế đối soát. Việc tăng timeout gateway có thể làm thay đổi triệu chứng nhưng không giải quyết backlog hoặc nguy cơ cấp trùng nếu luồng chưa có idempotency.

### 17.2. Ví dụ response để đối soát

Nếu việc tạo chứng chỉ được tiếp nhận bất đồng bộ:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Location: /v1/certificate-requests/cerq_5R1T

{
  "issuanceRequestId": "cerq_5R1T",
  "processingStatus": "PENDING"
}
```

Khi client kiểm tra sau đó:

```http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "issuanceRequestId": "cerq_5R1T",
  "processingStatus": "SUCCEEDED",
  "certificateId": "cert_7X3B"
}
```

`200 OK` ở đây chứng minh **truy vấn trạng thái thành công**, còn `SUCCEEDED` trong body biểu đạt **công việc cấp chứng chỉ đã hoàn tất** theo hợp đồng. Cần kiểm tra tính mới của dữ liệu và quyền đọc, không suy ra ý nghĩa nghiệp vụ chỉ từ mã HTTP.

## 18. Những hiểu lầm cần tránh

| Hiểu lầm | Vì sao sai | Cách làm rõ |
| --- | --- | --- |
| “500 là lỗi chắc chắn trong code nghiệp vụ.” | Gateway cũng là server và có thể tự phát 500. | Xác định tầng tạo response qua log/trace. |
| “502 nghĩa là upstream gửi HTTP 502.” | Gateway có thể tạo 502 khi chưa nhận response hợp lệ. | Xem upstream status và gateway error. |
| “504 nghĩa là API không xử lý.” | Upstream có thể commit sau thời hạn gateway. | Tra cứu kết quả nghiệp vụ trước retry. |
| “Cứ client timeout là HTTP 504.” | Client có thể không nhận status nào. | Tách transport exception khỏi HTTP response. |
| “Tăng timeout sẽ chữa mọi 504.” | Có thể che tắc nghẽn và kéo dài thời gian chờ. | Đo dependency latency, backlog và tính toán budget. |
| “Cứ 5xx là retry POST an toàn.” | Có thể tạo tác dụng phụ trùng. | Dùng idempotency, tra cứu kết quả và backoff giới hạn. |
| “Gateway nhận upstream 500 hợp lệ thì luôn chuyển thành 502.” | Không có quy tắc như vậy; gateway thường có thể chuyển 500. | Kiểm tra cấu hình rewrite/intercept status. |
| “502 và 504 luôn do cùng một đội gây ra.” | Triệu chứng ở gateway có thể bắt nguồn từ service hoặc mạng. | Phân công theo hop và bằng chứng kỹ thuật. |
| “Có request ID là biết request chưa commit.” | ID chỉ giúp liên kết bằng chứng. | Kiểm tra DB/audit/trạng thái nghiệp vụ. |
| “Đưa stack trace vào response giúp debug tốt hơn.” | Có thể lộ dữ liệu nhạy cảm và tạo phụ thuộc khó bảo trì. | Trả mã lỗi + request ID; chi tiết ở log bảo vệ. |
| “Mọi 500 đều phải sửa thành 503.” | Có lỗi nội bộ bất ngờ đúng với 500. | Chọn status theo ngữ nghĩa thật của sự cố. |
| “Không thấy log service nghĩa là service không nhận request.” | Sampling hoặc mất log có thể làm thiếu bằng chứng. | Đối chiếu nhiều nguồn quan sát và nghiệp vụ. |

## 19. Checklist trước khi chốt xử lý 500, 502 và 504

- [ ] Đã phân biệt 500, 502, 504 theo **ngữ nghĩa HTTP** và **vai trò thành phần phát response**.
- [ ] Xác định client nhận HTTP response hay chỉ thấy lỗi DNS/TLS/socket/timeout.
- [ ] Biết có bao nhiêu proxy/gateway và request đi qua những hop nào.
- [ ] Có request ID, trace context và cách liên kết log giữa gateway, service, dependency.
- [ ] Gateway log có status trả client, upstream status nếu có và loại lỗi connect/parse/timeout.
- [ ] Không coi 502 là bằng chứng upstream đã phát HTTP response.
- [ ] Không coi 504 hoặc 500 là bằng chứng thao tác nghiệp vụ chưa commit.
- [ ] Phân biệt timeout ở client, gateway, service và DB; biết deadline nào hết trước.
- [ ] Có ngân sách thời gian đầu cuối và chỉ số độ trễ theo hop, không chỉ một timeout tổng quát.
- [ ] Phân biệt 503 quá tải/bảo trì, 408 chờ request từ client, 429 rate limit và lỗi không có response.
- [ ] Response lỗi có schema/mã tương quan ổn định và không lộ thông tin nhạy cảm.
- [ ] Client chỉ retry khi lỗi có thể phục hồi và thao tác **an toàn theo hợp đồng**.
- [ ] Với lệnh tạo tài nguyên/thu tiền/giữ hàng, có idempotency và cách tra cứu/đối soát kết quả.
- [ ] Có giới hạn retry, backoff, jitter và kiểm soát khuếch đại tải.
- [ ] Nếu thao tác dài, đã cân nhắc `202 Accepted` với API trạng thái thay vì chờ đồng bộ quá lâu.
- [ ] Theo dõi tỷ lệ 500/502/504 theo route, service, upstream và thời gian, không chỉ tổng 5xx.
- [ ] Có bài kiểm thử tái hiện lỗi nội bộ, phản hồi upstream không hợp lệ, gateway timeout và client timeout.
- [ ] Mọi thay đổi status/error schema, retry guidance và timeout được quản lý như **thay đổi hợp đồng API**.

**Ghi nhớ:** **500** mô tả server gặp điều kiện nội bộ không dự kiến; **502** mô tả gateway/proxy nhận phản hồi upstream không hợp lệ; **504** mô tả gateway/proxy chờ upstream không kịp thời hạn. Muốn xác định nguyên nhân cần biết **ai phát response, request đã đi tới đâu và timeout nào đã hết**. Không mã nào trong ba mã tự chứng minh thao tác nghiệp vụ chưa xảy ra. Hợp đồng API đáng tin cậy phải hỗ trợ truy vết, xử lý lỗi, retry an toàn, idempotency, bảo mật và kiểm soát hiệu năng, để việc tích hợp vẫn đúng ngay cả khi mạng hoặc service gặp sự cố.
