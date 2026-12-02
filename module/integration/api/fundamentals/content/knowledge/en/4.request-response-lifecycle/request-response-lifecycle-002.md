# Luồng gọi từ ứng dụng khách qua các thành phần trung gian đến máy chủ

Trong module **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**. Hợp đồng đó không chỉ quy định client gửi gì và server trả gì: khi chạy thực tế, một lời gọi API còn đi qua mạng, cổng tiếp nhận, thành phần định tuyến, chính sách bảo mật và có thể cả những dịch vụ phía sau. Hiểu đường đi này giúp giải thích tại sao cùng một endpoint đôi khi trả kết quả nhanh, đôi khi bị từ chối, đôi khi timeout mặc dù dữ liệu đã được ghi.

Bài này thuộc chương **Vòng đời request–response và ranh giới lỗi qua mạng**, tập trung vào ba câu hỏi:

1. Một lời gọi HTTP đi từ ứng dụng khách đến chương trình xử lý nghiệp vụ qua những chặng nào?
2. Các thành phần trung gian có thể kiểm tra, chuyển tiếp, thay đổi hoặc tự trả response trong tình huống nào?
3. Khi xảy ra lỗi, client có thể kết luận được điều gì, và cần thiết kế bảo mật, độ tin cậy, hiệu năng ra sao?

Ví dụ xuyên suốt: **ứng dụng bán hàng** gọi API **dịch vụ kho** để giữ hai sản phẩm cho một đơn hàng. Tên miền, ID và payload sau đây là giả định nhằm minh họa kiến trúc; các thành phần thực tế tùy hệ thống có thể được gộp, bỏ qua hoặc bố trí theo thứ tự khác.

## 1. Bức tranh tổng thể: một yêu cầu có nhiều chặng

```mermaid
sequenceDiagram
    autonumber
    participant C as Ứng dụng khách
    participant D as DNS Resolver
    participant E as Edge / Reverse proxy
    participant G as API Gateway
    participant L as Load balancer
    participant S as Dịch vụ kho
    participant B as Cơ sở dữ liệu
    C->>D: Tra tên api.warehouse.example (nếu cần)
    D-->>C: Địa chỉ IP của điểm tiếp nhận
    C->>E: Thiết lập kết nối bảo mật và gửi HTTP request
    E->>G: Chuyển tiếp request
    G->>G: Xác thực, giới hạn, định tuyến theo chính sách
    G->>L: Chuyển tiếp đến nhóm dịch vụ
    L->>S: Chọn instance khỏe mạnh
    S->>S: Kiểm tra quyền và nghiệp vụ
    S->>B: Tạo bản ghi giữ hàng
    B-->>S: Kết quả giao dịch
    S-->>L: HTTP response
    L-->>G: Chuyển response
    G-->>E: Chuyển response
    E-->>C: HTTP status + headers + body (nếu có)
```

Sơ đồ là **luồng logic** của một lần gọi thành công, không phải cam kết mỗi hộp là một máy riêng. Trong nhiều kiến trúc, reverse proxy vừa cân bằng tải, gateway vừa xác thực, hoặc dịch vụ được gọi qua service mesh. Một số chặng không xuất hiện nếu client đã có địa chỉ IP, kết nối còn mở hoặc không dùng gateway.

**Điểm mấu chốt:** client thường chỉ trao đổi trực tiếp qua mạng với **điểm tiếp nhận công khai** (edge, gateway, reverse proxy hoặc server). Client không có kết nối trực tiếp tới cơ sở dữ liệu hay biết instance dịch vụ nội bộ nào xử lý request.

## 2. Từng chặng từ client đến server

### 2.1. Ứng dụng khách tạo request và thiết lập giới hạn chờ

Ứng dụng khách có thể là trình duyệt, ứng dụng di động, dịch vụ backend hoặc job định kỳ. Trước khi gửi, client phải biết ít nhất:

- **Đích:** URL, ví dụ `https://api.warehouse.example/v1/reservations`.
- **Hành động:** method, ví dụ `POST` để tạo yêu cầu giữ hàng.
- **Thông tin trao đổi:** headers, body, media type và cơ chế xác thực phù hợp hợp đồng.
- **Giới hạn tài nguyên:** timeout, khả năng retry, giới hạn số lần thử và cách theo dõi request.

Ví dụ request ở dạng HTTP/1.1 dễ đọc:

```http
POST /v1/reservations HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
Idempotency-Key: checkout-2026-0042
X-Request-Id: req-7c91

{
  "externalOrderId": "checkout-2026-0042",
  "warehouseId": "WH-HCM",
  "items": [
    { "sku": "SKU-101", "quantity": 2 }
  ]
}
```

Client dùng `Content-Type` để nói body **đang gửi** là JSON và `Accept` để đề nghị định dạng **muốn nhận**. `Idempotency-Key` là quy ước API có thể hỗ trợ nhằm chống xử lý trùng khi gửi lại; HTTP không mặc định xử lý khóa này. `X-Request-Id` là ví dụ mã theo dõi do hệ thống tự quy định, không phải header bắt buộc của HTTP.

Trong chương trình thật, HTTP client thường tự thêm thông tin cần thiết để truyền body và quản lý connection pool. Người viết tích hợp cần cấu hình cách tạo request, mã hóa dữ liệu, bắt lỗi, đóng/hủy request và timeout hợp lý.

### 2.2. Phân giải tên miền: URL trở thành địa chỉ kết nối

Thông thường client hoặc môi trường chạy tra DNS để tìm địa chỉ IP phù hợp với tên `api.warehouse.example`. Việc tra cứu có thể sử dụng cache của ứng dụng, hệ điều hành hoặc DNS resolver; đôi khi kết quả là địa chỉ của CDN/load balancer chứ không phải máy chạy nghiệp vụ.

```text
Client có URL: https://api.warehouse.example/v1/reservations
                    |
                    v
DNS trả IP của điểm tiếp nhận (ví dụ: edge / load balancer)
                    |
                    v
Client bắt đầu kết nối mạng tới đích đã chọn
```

DNS **không hiểu JSON body** và thường không quyết định server sẽ xử lý đơn nào. Thất bại phân giải tên hoặc địa chỉ không truy cập được có thể ngăn lời gọi trước khi request HTTP đến ứng dụng. Không nên suy ra instance backend từ địa chỉ IP nhìn thấy tại client: DNS, CDN, proxy và cân bằng tải có thể che lớp triển khai phía sau.

Trong cấu hình dùng explicit HTTP proxy, chi tiết bên nào phân giải tên hoặc thiết lập đường nối có thể khác với luồng trực tiếp trong sơ đồ. Cần phân biệt cấu hình proxy thực tế trước khi chẩn đoán DNS.

### 2.3. Kết nối mạng và TLS: đến được điểm tiếp nhận chưa?

Với HTTPS, client và đầu bên kia của chặng kết nối phải thiết lập đường truyền được bảo vệ:

- HTTP/1.1 và HTTP/2 thường chạy trên **TCP**, HTTPS sử dụng **TLS**; HTTP/2 có thể đồng thời truyền nhiều luồng HTTP trên một kết nối.
- HTTP/3 chạy trên **QUIC** với bảo vệ mật mã tương ứng; không dùng TCP cho luồng HTTP/3.
- Hai phía có thể thương lượng giao thức ứng dụng qua **ALPN**. Client thường kiểm tra chứng chỉ TLS và tên máy chủ trước khi trao đổi nội dung nhạy cảm.
- Kết nối đã mở có thể được **tái sử dụng**, vì vậy không phải mỗi request đều tạo một kết nối, bắt tay TLS và phân giải DNS mới.

Nếu TLS kết thúc tại edge, đó là nơi client xác thực chứng chỉ và trao đổi HTTP trên kết nối của mình. Edge có thể mở một kết nối TLS **khác** tới gateway hoặc backend, hoặc sử dụng một đường truyền nội bộ theo cấu hình. Vì vậy, khẳng định “request đã dùng HTTPS” chỉ mô tả một chặng cụ thể nếu chưa kiểm tra các chặng sau.

Các lỗi thường thấy tại bước này: `DNS lookup failed`, `connection refused`, `connect timeout`, lỗi chứng chỉ hoặc TLS handshake. Nếu client chưa gửi được request, chưa có căn cứ để nói nghiệp vụ đã chạy.

### 2.4. Edge, CDN, WAF và reverse proxy: nơi tiếp nhận bên ngoài

**Edge** là cách gọi điểm tiếp nhận gần client ở góc nhìn mạng. Tùy triển khai, nơi này có thể là CDN, Web Application Firewall (WAF), reverse proxy hoặc một thành phần kết hợp.

| Thành phần | Việc có thể làm | Hệ quả đối với request–response |
| --- | --- | --- |
| **CDN / HTTP cache** | Phục vụ bản sao response khi cache hợp lệ. | Một số `GET` có thể được trả ngay ở edge, không cần gọi service gốc. |
| **WAF** | Kiểm tra và chặn lưu lượng theo quy tắc bảo vệ ứng dụng. | Có thể tự trả `403` hoặc trang lỗi trước khi request đến backend. |
| **Reverse proxy** | Nhận request, chọn upstream, truyền request/response, giới hạn kích thước và thời gian chờ. | Có thể thay đổi/chuẩn hóa headers; cũng có thể sinh `502`/`504`. |
| **TLS termination** | Giải mã HTTPS ở đầu nhận, tùy chính sách mở kết nối mới vào trong. | Ranh giới bảo mật của mỗi chặng cần được xác định riêng. |

Không phải mọi CDN đều cache mọi endpoint. Với API tạo đơn bằng `POST`, response cá nhân hóa hoặc dữ liệu tồn kho thay đổi nhanh, phải thiết kế rõ chính sách cache. Không thể kết luận “server đã chạy” chỉ vì client nhận được một status HTTP từ edge.

### 2.5. API gateway: áp dụng chính sách và chọn tuyến

Gateway có thể dựa trên host, path, method và cấu hình để chọn dịch vụ đích. Những nhiệm vụ thường gặp:

- Kiểm tra token hoặc khóa truy cập theo cơ chế hệ thống sử dụng.
- Áp dụng rate limit, quota, kích thước request và các điều kiện cho phép gọi.
- Định tuyến `/v1/reservations` đến dịch vụ kho, `/v1/payments` đến dịch vụ thanh toán.
- Ghi metric, gắn request ID/trace context; một số gateway còn chuyển đổi protocol hoặc representation nếu được cấu hình.

Gateway **có thể từ chối request mà không chuyển tiếp**. Ví dụ, token hết hạn dẫn đến `401`, vượt giới hạn tốc độ có thể nhận `429`. Cả hai đều là HTTP response thực sự, dù logic tạo đơn trong dịch vụ kho chưa thực thi.

**Không mặc định gateway thay thế quyền nghiệp vụ ở service.** Gateway có thể xác thực caller, nhưng dịch vụ kho vẫn phải kiểm tra caller có được giữ hàng ở `WH-HCM` hay không và kiểm tra dữ liệu hợp lệ. Cơ chế xác thực giữa các service nội bộ, truyền danh tính đã xác minh và phạm vi quyền cần được định nghĩa rõ.

### 2.6. Load balancer hoặc ingress: chọn nơi chạy backend

Sau khi xác định tuyến, hệ thống có thể cần chọn **một instance** trong nhiều bản sao của dịch vụ kho. Load balancer hoặc ingress controller dựa vào cấu hình và tình trạng hoạt động để phân phối lưu lượng.

```text
              Gateway
                 |
          Load balancer
           /     |     \
          v      v      v
       Kho A   Kho B   Kho C
       healthy healthy unhealthy
          \      |
           \----> xử lý request
```

Ví dụ này minh họa lựa chọn từ những instance được xem là sẵn sàng; một deployment thật có thể có readiness probe, circuit breaker, trọng số, sticky session hoặc nhiều tầng cân bằng tải. **Health check đạt** chỉ cho biết một số điều kiện sức khỏe/khả dụng đã qua kiểm tra, không bảo đảm truy vấn cơ sở dữ liệu hay mọi luồng nghiệp vụ đều thành công.

Load balancing giúp mở rộng năng lực và hạn chế phụ thuộc vào một instance. Ngược lại, nếu session hoặc dữ liệu tạm chỉ nằm trong bộ nhớ của một instance, request kế tiếp có thể rơi vào nơi khác. API phục vụ nhiều instance nên lưu trạng thái cần chia sẻ ở hệ thống thích hợp, hoặc ghi rõ điều kiện về session.

### 2.7. Ứng dụng server xử lý nghiệp vụ và gọi tài nguyên phía sau

Khi request đã đến service, một pipeline xử lý có thể gồm:

1. Đọc và giải mã method, path, headers, body; áp dụng các giới hạn kích thước/định dạng.
2. Xác thực và **phân quyền thực sự** theo đối tượng, kho, người gọi.
3. Kiểm tra schema JSON, tồn tại của `sku`, số lượng dương và quy tắc giữ hàng.
4. Thực thi nghiệp vụ, thao tác cơ sở dữ liệu hoặc gọi một service khác.
5. Quyết định HTTP status, headers và body phản hồi theo hợp đồng.

Dịch vụ kho có thể gọi thêm database, cache, hàng đợi hoặc các service nội bộ. Chúng là **những phụ thuộc bổ sung**, mỗi phụ thuộc có network hop, timeout, lỗi và chính sách retry riêng. HTTP client chỉ thấy response cuối cùng từ đường đi của lời gọi ban đầu; nó không tự biết service đã thực hiện bao nhiêu cuộc gọi nội bộ.

Ví dụ server tạo bản ghi giữ hàng, rồi tạo response:

```http
HTTP/1.1 201 Created
Content-Type: application/json
Location: /v1/reservations/res_8472
Cache-Control: no-store
X-Request-Id: req-7c91

{
  "id": "res_8472",
  "externalOrderId": "checkout-2026-0042",
  "warehouseId": "WH-HCM",
  "status": "reserved"
}
```

`201 Created` mô tả việc tạo tài nguyên theo HTTP; `"reserved"` mô tả trạng thái nghiệp vụ của bản ghi. Cả response lẫn quy tắc tạo tài nguyên cần được công bố trong hợp đồng API.

### 2.8. Chiều trả về: response đi qua các chặng trung gian

Sau khi service trả response, load balancer, gateway và edge chuyển tiếp nó tới client theo liên kết/cơ chế proxy tương ứng. Những thành phần này có thể thêm hoặc loại bỏ một số headers, nén response, áp dụng chính sách cache, ghi metric hay thay thế response khi phát hiện lỗi upstream.

**Không thể khẳng định mọi response client nhận đều do service tạo.** Một số nhánh hợp lệ:

```text
Client -- request --> WAF ------> 403  (WAF chặn; service không chạy)
Client -- request --> Gateway --> 429  (rate limit; service không chạy)
Client -- GET -----> Cache -----> 200  (cache hit; service không chạy lần này)
Client -- request --> Gateway --> Service --> 201  (service xử lý thành công)
Client -- request --> Proxy ----> 504  (proxy chờ upstream quá lâu)
```

Khi edge phục vụ cache hit, response có thể phản ánh dữ liệu do service tạo **ở lần trước**. Với `304 Not Modified`, bên quản lý cache/client có thể tái sử dụng representation sẵn có. Thiết kế cache cho API liên quan đến an toàn dữ liệu, tính mới và sự nhất quán, không chỉ tốc độ.

## 3. Ranh giới tin cậy và nguồn gốc thông tin

Một request có thể qua nhiều vùng quản trị: thiết bị client, Internet, edge công khai, mạng nội bộ, cụm service và kho dữ liệu. Ranh giới này ảnh hưởng đến việc **tin ai và tin trường thông tin nào**.

| Thông tin / ranh giới | Điều cần hiểu khi thiết kế |
| --- | --- |
| `Authorization` hoặc cookie | Là thông tin xác thực do client mang đến; xác minh token/session, phạm vi quyền và chính sách tại nơi thích hợp. Không ghi bí mật nguyên văn vào log. |
| `Host` / `:authority` | Gợi ý đích HTTP client muốn truy cập (HTTP/1.1 dùng `Host`, HTTP/2 và HTTP/3 dùng pseudo-header `:authority`); gateway cần kiểm tra host hợp lệ. |
| `Forwarded` / `X-Forwarded-For` | Proxy có thể ghi thông tin client gốc và các hop. Header do client tự gửi có thể **giả mạo**; chỉ dựa vào phần đã được proxy đáng tin cậy kiểm soát. |
| `X-Forwarded-Proto` | Có thể diễn đạt scheme ban đầu khi TLS kết thúc ở proxy; cần cấu hình proxy tin cậy trước khi dùng để xác định URL hoặc chuyển hướng. |
| `traceparent` (W3C Trace Context) | Mang định danh và quan hệ trace giữa các chặng; cần giới hạn, làm sạch hoặc tạo trace mới theo chính sách tiếp nhận từ nguồn không tin cậy. |
| `X-Request-Id` | Mã đối chiếu log theo quy ước hệ thống; các hop phải thống nhất việc chấp nhận/tạo và trả mã. |

Ví dụ, nếu server lấy địa chỉ client trực tiếp từ `X-Forwarded-For` do bất kỳ người gọi nào gửi lên, kẻ tấn công có thể giả IP để né chính sách. Cấu hình đáng tin cậy phải xác định những reverse proxy nào được phép thêm thông tin này và cách loại bỏ giá trị không đáng tin.

Khi proxy chấm dứt TLS rồi mở kết nối mới, **mã hóa phía client không tự bảo đảm mã hóa trên mọi chặng nội bộ**. Tùy yêu cầu bảo mật, các hệ thống có thể dùng TLS hoặc mTLS cho luồng gateway–service và service–service, chính sách mạng, quản lý chứng chỉ và phân quyền tối thiểu.

## 4. Ranh giới lỗi: client thực sự biết được gì?

Điểm dễ nhầm nhất của hệ phân tán là **kết quả nhìn thấy tại client có thể khác với trạng thái nghiệp vụ đã xảy ra tại server**.

| Chặng xảy ra sự cố | Client có thể thấy | Kết luận an toàn |
| --- | --- | --- |
| DNS không phân giải hoặc không thể thiết lập kết nối | Lỗi DNS/connection; không có HTTP status | Thường request chưa đến nơi nhận; cần kiểm tra tại chặng mạng. |
| TLS handshake thất bại | Lỗi TLS/chứng chỉ; không có HTTP response nghiệp vụ | Kết nối bảo mật với bên nhận chưa hoàn tất. |
| WAF/gateway chặn | `401`, `403`, `413` hoặc `429` tùy chính sách | Một thành phần phía trước đã trả response; service nghiệp vụ có thể chưa được gọi. |
| Load balancer không có upstream sẵn sàng | Có thể `503 Service Unavailable` | Không có bảo đảm request được chuyển tới instance nghiệp vụ nào. |
| Upstream trả phản hồi không hợp lệ hoặc proxy gặp lỗi kết nối upstream | Có thể `502 Bad Gateway` | Proxy thất bại trong trao đổi với upstream; tình trạng thao tác phía sau còn phụ thuộc thời điểm lỗi. |
| Gateway hết thời gian chờ upstream | Có thể `504 Gateway Timeout` | Gateway không kịp nhận response phù hợp; **không đủ dữ liệu kết luận server chưa thực hiện side effect**. |
| Service kiểm tra nghiệp vụ không đạt | `400`, `409` hoặc `422` theo hợp đồng | Có response lỗi từ một thành phần thực thi/kiểm tra; cần đọc mã và body để xử lý. |
| Client tự timeout hoặc mất kết nối sau khi gửi body | Ngoại lệ timeout/reset; có thể không có HTTP response | Trạng thái phía server là **chưa biết**; request có thể đã được thực thi. |

Lưu ý: status `4xx`/`5xx` không đủ để xác định **chính xác thành phần phát ra** trong mọi kiến trúc. Gateway có thể chuyển nguyên status từ service hoặc thay response. Chẩn đoán cần dựa trên log và trace tương ứng.

### 4.1. Tình huống response bị mất sau khi ghi dữ liệu

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway / proxy
    participant S as Service kho
    participant D as Database
    C->>P: POST /v1/reservations (key K)
    P->>S: Chuyển request
    S->>D: Ghi bản giữ hàng
    D-->>S: Commit thành công
    S-->>P: 201 Created
    Note over P,C: Kết nối tới client bị mất / hết thời gian chờ
    P--xC: Client không nhận được 201
    Note over C: Không biết giữ hàng đã thành công hay chưa
```

Trường hợp này nguy hiểm nếu client tự động gửi lại `POST` mà server không có biện pháp chống lặp: một lần thanh toán hoặc giữ hàng có thể bị thực hiện hai lần. Phương án thiết kế tùy hợp đồng:

- **Tra cứu kết quả** theo mã nghiệp vụ duy nhất (ví dụ `externalOrderId`) hoặc theo ID thao tác nếu API hỗ trợ.
- **Gửi lại cùng Idempotency-Key và cùng payload** khi API đã công bố cơ chế idempotency: server cần có cách lưu/đồng bộ kết quả để tránh xử lý trùng theo phạm vi và thời hạn đã định.
- **Retry có giới hạn** với backoff và jitter khi lỗi có tính tạm thời; chỉ tự động retry thao tác có side effect khi bảo đảm an toàn lặp.
- **Đối soát bất đồng bộ** nếu giao dịch gồm nhiều hệ thống, tránh coi mất response là giao dịch chắc chắn thất bại.

Idempotency không đến từ việc thêm một header bất kỳ. Hai phía phải thống nhất phạm vi duy nhất của khóa, thời hạn lưu, xử lý khi cùng khóa nhưng body khác, và hành vi khi request đầu đang xử lý.

### 4.2. Timeout ở từng chặng và ngân sách thời gian

Một request có thể có nhiều giới hạn thời gian: DNS, connect timeout, TLS handshake, thời gian chờ gateway–upstream, truy vấn database, thời gian chờ đọc body và **deadline tổng** của client. Nếu các giới hạn không phối hợp, request có thể tiếp tục xử lý phía sau dù client đã bỏ chờ, lãng phí tài nguyên và làm phức tạp retry.

Ví dụ **minh họa**, không phải con số khuyến nghị chung:

```text
Client đặt deadline tổng: 2.000 ms
  - Kết nối và đi qua edge:      150 ms
  - Gateway xử lý/định tuyến:     30 ms
  - Service + database:         500 ms
  - Đường trả response:          80 ms
  - Phần dư cho dao động:      1.240 ms
```

Nếu một nhánh backend treo quá deadline, tổng thời gian không tự cộng đẹp như sơ đồ: các hop có thể chờ đồng thời, tái thử và xếp hàng. Một hệ thống tin cậy thường cần deadline truyền qua các lời gọi, hủy công việc còn hủy được khi caller đã dừng, giới hạn đồng thời và bảo vệ upstream trước bão retry.

## 5. Theo dõi một lời gọi xuyên suốt

Khi client báo “API trả `504`”, cần xác định request đã tới chặng nào và thời gian được dùng ở đâu. **Correlation ID** và **distributed tracing** giúp nối các bản ghi tại edge, gateway và service.

```text
Client                 requestId=req-7c91
  Edge                 requestId=req-7c91; upstream=gw
    Gateway            requestId=req-7c91; route=/v1/reservations
      InventorySvc     requestId=req-7c91; operation=reserve
        Database       trace/span liên kết với InventorySvc
```

Trong hệ thống dùng tracing chuẩn, `traceparent` cung cấp thông tin trace và quan hệ span; không đồng nghĩa mọi thành phần đều ghi cùng span ID. `X-Request-Id` có thể tiện cho hỗ trợ vận hành, còn trace ID và span ID giúp đo từng đoạn xử lý. Các trường này chỉ có ích khi được truyền và ghi nhất quán, có chính sách thu thập/giữ log và không tiết lộ thông tin bí mật.

Một số câu hỏi chẩn đoán quan trọng:

1. Client có **HTTP status** hay chỉ có ngoại lệ DNS, TLS, timeout?
2. Status được edge/gateway phát sinh hay service trả về? Có log/trace nào xác nhận?
3. Chặng nào chiếm nhiều thời gian: kết nối, gateway, xếp hàng, service, database hay truyền response?
4. Có retry tự động nào ở client/proxy khiến một lời gọi logic phát sinh nhiều lần gửi HTTP không?
5. Nếu thao tác đã gây side effect, client có cách tra cứu hoặc đối soát kết quả để tránh trùng không?

Ví dụ với `curl`, có thể xem thông tin của **chặng kết nối nhìn từ máy chạy lệnh**:

```bash
curl --verbose --max-time 10 \
  --header 'Accept: application/json' \
  'https://api.warehouse.example/v1/health'
```

Lệnh chỉ mang tính minh họa: endpoint `/v1/health` có thể không tồn tại, và tên miền `.example` là miền dành cho ví dụ. `--verbose` có thể in headers và chi tiết kết nối; **không dùng nguyên lệnh có token thật rồi chia sẻ log công khai**. Ngoài ra, khi chạy từ máy có proxy, kết quả phản ánh cả cấu hình proxy của máy đó.

## 6. Lựa chọn thiết kế ảnh hưởng đến bảo mật, hiệu năng và khả năng tương thích

| Lựa chọn | Lợi ích kỳ vọng | Điều kiện và giới hạn |
| --- | --- | --- |
| **Gateway tập trung** | Một điểm quản lý tuyến, chính sách, đo lường. | Tránh tạo nút nghẽn; quy định rõ ranh giới trách nhiệm với service. |
| **Nhiều instance + load balancer** | Tăng năng lực và khả năng chịu lỗi instance. | Health check, dữ liệu dùng chung, quản lý kết nối và triển khai phiên bản nhất quán. |
| **Kết nối giữ lâu / pool** | Giảm chi phí DNS, TCP/TLS handshake cho mỗi request. | Giới hạn kết nối, idle timeout, vòng đời DNS và phân phối tải hợp lý. |
| **HTTP/2 hoặc HTTP/3** | Có khả năng ghép nhiều luồng request trên kết nối, giảm chi phí ở điều kiện phù hợp. | Cần hỗ trợ end to end ở các chặng liên quan; HTTP version có thể khác nhau giữa client–edge và edge–upstream. |
| **Cache ở edge/proxy** | Giảm tải và độ trễ cho dữ liệu thích hợp. | Phân biệt dữ liệu công khai/cá nhân; kiểm soát khóa cache, TTL, invalidation và các quy tắc `Cache-Control`/`Vary`. |
| **Timeout và retry ở nhiều tầng** | Giảm ảnh hưởng sự cố tạm thời. | Phối hợp ngân sách và số lần thử; tránh mỗi tầng retry làm số request tăng cấp số nhân. |
| **TLS/mTLS qua các ranh giới** | Bảo vệ các hop theo mô hình đe dọa. | Quản lý certificate, danh tính workload và quyền; TLS termination cần được mô tả rõ. |
| **Triển khai phiên bản API** | Cho phép nhiều client đồng thời sử dụng hợp đồng ổn định. | Gateway định tuyến đúng version; backend không được âm thầm đổi schema, method hoặc ngữ nghĩa status gây gãy tích hợp. |

### Vì sao chỉ đo “thời gian xử lý ở server” là chưa đủ?

Một backend có thể hoàn thành nghiệp vụ trong 80 ms nhưng client vẫn thấy 1,5 giây do tra DNS, bắt tay kết nối, hàng đợi ở gateway, nghẽn mạng hoặc tải response lớn. Ngược lại, một API nhanh tại gateway nhưng database chậm có thể gây `504`. Muốn tối ưu đúng, hãy đo **độ trễ end to end** cùng độ trễ của các chặng, tỷ lệ lỗi và retry; tránh suy đoán chỉ từ một metric.

Hình dung công thức gần đúng với một lần gọi không retry:

```text
Độ trễ quan sát ở client
  ≈ chuẩn bị/kết nối
  + thời gian truyền và chờ ở các hop
  + thời gian ứng dụng + phụ thuộc dữ liệu
  + thời gian truyền response
```

Đây là mô hình tư duy, không phải quy tắc cộng cứng: có kết nối tái sử dụng, xử lý song song, ghép luồng hoặc chặng bị che bởi cache.

## 7. Bài tập tình huống và cách suy luận

**Tình huống A — client nhận `429 Too Many Requests` gần như tức thì.** Bạn có thể khẳng định dịch vụ kho đã đọc body chưa?

Không. Gateway hoặc edge có thể đã giới hạn tốc độ trước khi chuyển tiếp. Cần kiểm tra request ID/log tại gateway và service. Hướng xử lý có thể là tôn trọng `Retry-After` nếu có, điều chỉnh tốc độ theo hợp đồng và tránh retry đồng loạt.

**Tình huống B — client gửi `POST` rồi timeout; cơ sở dữ liệu xuất hiện bản giữ hàng mới.** Vì sao retry tự động có thể gây lỗi?

Server có thể đã commit trước khi response bị mất. Retry thiếu cơ chế chống trùng có thể tạo bản ghi thứ hai. Thiết kế API nên có cách đối chiếu theo mã nghiệp vụ và/hoặc khóa idempotency được xử lý bền vững.

**Tình huống C — cùng một URL, client A nhận dữ liệu cũ, client B nhận dữ liệu mới.** Nên kiểm tra đâu?

Kiểm tra cache ở browser, reverse proxy/CDN, `Cache-Control`, `Vary`, khóa cache theo quyền người dùng, TTL và invalidation. Cũng cần xem backend có nhiều instance đọc từ nguồn dữ liệu nhất quán hay không. Chênh lệch response không tự động có nghĩa hai client đang gọi hai API khác nhau.

**Tình huống D — backend trả `200` trong log nhưng client thấy `502`.** Có phải backend không hề thành công?

Không nhất thiết. Có thể proxy gặp lỗi với kết nối upstream, response không hợp lệ, response chưa được gửi đủ hoặc lỗi phát sinh ở một lần thử khác. Cần đối chiếu **cùng request/trace**, mốc thời gian và log trên từng hop để xác định diễn biến.

## Ghi nhớ

Luồng gọi API thường trải qua **client → phân giải/thiết lập kết nối → edge/proxy/gateway → cân bằng tải → service và phụ thuộc nội bộ → đường trả response**. Mỗi chặng có thể áp dụng chính sách, sửa đổi hoặc tự trả HTTP response. Vì vậy:

- **Nhận được HTTP response** chưa chứng minh service nghiệp vụ đã xử lý.
- **Không nhận được response** chưa chứng minh thao tác phía server thất bại.
- **Bảo mật và danh tính** cần được xác nhận ở từng ranh giới tin cậy, nhất là với TLS termination và forwarded headers.
- **Độ tin cậy và hiệu năng** phụ thuộc vào timeout, retry, idempotency, quan sát xuyên chặng và khả năng chịu lỗi của các thành phần trung gian.

Khi viết hợp đồng tích hợp, hãy mô tả không chỉ request/response mẫu mà cả điểm tiếp nhận, chính sách truy cập, mã lỗi có thể do gateway sinh ra, điều kiện retry, cách đối soát khi timeout và cơ chế theo dõi request. Chính những thông tin đó giúp bên tích hợp xử lý được hành vi thật của hệ thống phân tán.
