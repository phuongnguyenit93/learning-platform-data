# Tác động của proxy, gateway và cân bằng tải lên hành vi quan sát được

Khi một ứng dụng gọi `POST /v1/orders`, lời gọi thường không đi thẳng từ client đến code xử lý đơn hàng. Nó có thể đi qua DNS, CDN, proxy, thiết bị cân bằng tải, API gateway, service mesh và nhiều backend trước khi có phản hồi. **Thứ client quan sát được là kết quả của toàn bộ chuỗi trung gian**, không nhất thiết là điều mà một backend riêng lẻ đã thực hiện.

Ví dụ, gateway có thể trả `504 Gateway Timeout` trong khi backend vừa ghi thành công một đơn hàng nhưng trả phản hồi quá muộn. Một proxy có thể đổi `/public/v1/orders` thành `/v1/orders` trước khi gửi tới backend. Một lớp cache có thể trả `200 OK` mà không gọi backend ở lần yêu cầu đó. Một bộ cân bằng tải có thể đưa hai request liên tiếp đến hai replica khác nhau.

Trong hợp đồng tích hợp API, điều này ảnh hưởng trực tiếp đến cách thiết kế **request–response, ID tài nguyên, bảo mật, thời gian chờ, retry, hiệu năng và khả năng tương thích**. Muốn vận hành đúng, phải phân biệt hành vi của client, các thành phần trung gian và hệ thống xử lý nghiệp vụ.

## 1. Một request có thể đi qua những lớp nào?

Ví dụ kiến trúc:

~~~mermaid
flowchart LR
    C["Client / hệ thống đối tác"] --> E["CDN / edge proxy / WAF"]
    E --> L["Load balancer"]
    L --> G["API gateway"]
    G --> S["Orders service"]
    S --> D[("Database")]
    G --> A["Inventory service"]
~~~

Đường đi cụ thể không cố định: một gateway có thể đồng thời làm reverse proxy và load balancer; CDN có thể thực hiện TLS termination, WAF và caching; trong một số hệ thống client đi trực tiếp đến gateway. Sơ đồ là mô hình minh họa để xác định **ranh giới trách nhiệm**.

| Thành phần | Vai trò thường gặp | Tác động client có thể quan sát |
| --- | --- | --- |
| Forward proxy | Đại diện phía client truy cập máy chủ ngoài | Có thể giới hạn đích, đổi kết nối, chặn request hoặc yêu cầu xác thực proxy |
| Reverse proxy | Đại diện phía server nhận và chuyển tiếp request | Đổi header, route, buffer body, cache, timeout hoặc phát sinh lỗi |
| API gateway | Điểm vào chung áp dụng định tuyến và chính sách API | Xác thực, phân quyền sơ bộ, rate limit, biến đổi request/response, phiên bản, retry |
| Load balancer tầng 4 (L4) | Phân phối kết nối theo TCP/UDP và thông tin mạng | Chọn đích, đóng kết nối, health check; thường không hiểu path HTTP |
| Load balancer tầng 7 (L7) | Phân phối dựa trên HTTP host, path, method hoặc header | Route theo API, thay header, đặt timeout, trả lỗi HTTP |
| CDN / edge cache | Đưa nội dung gần client và lưu phản hồi khi thích hợp | Trả phản hồi từ cache, thêm header, khác độ trễ hoặc thời điểm cập nhật |
| WAF | Phát hiện/chặn request theo chính sách bảo vệ ứng dụng | Có thể trả `403` hoặc lỗi bảo vệ trước khi request đến ứng dụng |
| Service mesh / sidecar | Điều phối giao tiếp giữa các dịch vụ | mTLS, retry, giới hạn thời gian, circuit breaker, telemetry, chọn replica |

**Không nên đồng nhất tên sản phẩm với vai trò:** một thành phần có thể đảm nhiệm nhiều chức năng; ý nghĩa thực tế phụ thuộc cấu hình và vị trí trong đường đi. Với L4 load balancer không giải mã HTTP, không nên giả định nó có thể tự sửa JSON hoặc đọc `Authorization`. Muốn áp chính sách theo route và header, cần một thành phần có khả năng xử lý giao thức ứng dụng tại vị trí thích hợp.

### Những lớp tồn tại ở đâu?

~~~text
Ứng dụng client
  ↓ HTTP request (logical operation)
Thư viện HTTP, DNS, TCP/TLS
  ↓
Edge / CDN / WAF
  ↓ có thể có một kết nối TLS mới đến origin
Load balancer / API gateway
  ↓ có thể rewrite, retry, buffer và mở kết nối khác
Backend ứng dụng
  ↓
Database / dịch vụ phụ thuộc
~~~

Mỗi mũi tên có thể là **một kết nối hoặc stream khác nhau**. Kết nối client–gateway và gateway–backend có thể dùng phiên bản HTTP khác nhau. Do đó “TLS ở phía client thành công” chưa đủ để khẳng định kết nối gateway–backend cũng an toàn hoặc đã được thiết lập.

## 2. Phân biệt ba sự thật: client thấy gì, gateway làm gì, backend đã làm gì?

Một request đi qua trung gian có ba góc nhìn:

1. **Client:** đã gửi bytes nào, đã nhận HTTP status và body đầy đủ chưa, có timeout hoặc reset không?
2. **Gateway/proxy:** đã nhận và xác thực request chưa, đã chọn upstream nào, có phục hồi kết nối, retry, trả cache hay tạo phản hồi lỗi không?
3. **Backend:** handler có chạy không, đã commit giao dịch hoặc gửi sự kiện chưa, phản hồi được tạo lúc nào?

Bảng sau minh họa vì sao ba góc nhìn không luôn trùng nhau:

| Điều client quan sát | Điều có thể thực sự xảy ra | Kết luận đúng |
| --- | --- | --- |
| `200 OK` | Gateway trả dữ liệu từ cache | Không mặc định backend đã được gọi lần này |
| `201 Created` + `Location` | Backend tạo tài nguyên và phản hồi đi qua gateway | Có thể dùng URI công bố để đọc lại theo hợp đồng |
| `401 Unauthorized` | Gateway chặn do thiếu/không hợp lệ token | Handler nghiệp vụ có thể chưa chạy |
| `429 Too Many Requests` | Gateway áp rate limit | Không nhất thiết backend bị quá tải |
| `502 Bad Gateway` | Gateway gặp lỗi khi giao tiếp upstream hoặc nhận phản hồi không hợp lệ | Chưa đủ để kết luận trạng thái giao dịch |
| `503 Service Unavailable` | Gateway không có upstream khỏe hoặc backend quá tải | Phân tích nguồn phát lỗi và chính sách retry |
| `504 Gateway Timeout` | Gateway chờ upstream quá hạn | Backend có thể đang chạy hoặc đã commit |
| Client timeout, không nhận status | Một trong nhiều đoạn mạng hoặc tầng đã vượt hạn chót của client | Kết quả nghiệp vụ **chưa xác định** |
| `200 OK` nhưng body bị cắt | Kết nối hỏng sau khi headers được gửi | Phản hồi chưa được đọc đầy đủ hoặc chưa hợp lệ |

**Trạng thái HTTP là quan sát trên một lần giao tiếp, không phải chứng cứ tuyệt đối về mọi hiệu ứng nghiệp vụ xảy ra phía sau.** Đặc biệt, với thao tác tạo đơn, thanh toán hoặc xuất hàng, cần có cách đối soát kết quả khi mạng lỗi.

## 3. Tác động đến thời gian chờ và deadline của toàn lời gọi

Mỗi hop có thể đặt timeout riêng:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Orders API
    participant I as Inventory
    C->>G: POST /v1/orders (deadline client: 3 giây)
    G->>O: Chuyển tiếp (upstream timeout: 2 giây)
    O->>I: Giữ tồn kho (timeout: 1,5 giây)
    I-->>O: Kết quả
    O-->>G: Phản hồi tạo đơn (có thể đến muộn)
    G-->>C: Phản hồi hoặc lỗi từ gateway
~~~

Các mức giới hạn trên chỉ để minh họa. **Mỗi thành phần có thể bắt đầu đếm thời gian ở thời điểm khác nhau** và giới hạn có thể áp dụng cho kết nối, chờ response headers, khoảng im lặng giữa các byte hoặc toàn bộ request. Vì vậy không thể chỉ cộng ba timeout rồi suy ra thời gian client chắc chắn chờ.

### Các loại thời gian dễ bị lẫn

| Giới hạn | Được áp dụng ở đâu | Ý nghĩa |
| --- | --- | --- |
| Client connect timeout | Client → edge/gateway | Chờ thiết lập kết nối mới |
| Client overall deadline | Client | Tối đa thời gian client còn chấp nhận toàn lời gọi theo phạm vi định nghĩa |
| Gateway upstream connect timeout | Gateway → backend | Chờ mở kết nối upstream |
| Gateway upstream response timeout | Gateway → backend | Chờ phản hồi hoặc giai đoạn phản hồi theo cấu hình |
| Proxy idle timeout | Kết nối hoặc stream | Ngắt khi không có hoạt động đủ lâu |
| Backend handler timeout | Backend | Giới hạn thời gian xử lý handler |
| Dependency timeout | Backend → DB/service khác | Giới hạn chờ hệ thống phụ thuộc |
| Connection drain timeout | Gateway/load balancer khi ngừng replica | Thời gian cho request/kết nối cũ hoàn tất trước khi đóng |

Một **idle timeout** không mặc nhiên giới hạn tổng thời gian request: nếu truyền một chút dữ liệu định kỳ, stream có thể kéo dài. Ngược lại, một **overall deadline** ngắn có thể cắt luồng dù dữ liệu vẫn chảy đều.

### Thứ tự timeout gây ra những phản hồi khác nhau

Giả sử client chờ tối đa 3 giây, gateway chờ upstream tối đa 2 giây:

- Gateway hết hạn trước, có thể trả `504 Gateway Timeout` cho client vào khoảng giây thứ hai, nếu còn khả năng tạo phản hồi.
- Nếu client hết hạn trước hoặc đường truyền bị ngắt, client có thể thấy một exception mà **không nhận được mã HTTP nào**.
- Backend có thể vẫn đang xử lý nếu tín hiệu hủy không được truyền hoặc không được xử lý.
- Một proxy có thể đóng kết nối trước hạn chót của client do idle timeout hoặc giới hạn tải; client thấy reset/thất bại đọc.

Cần thiết kế **ngân sách thời gian từ đầu đến cuối**, truyền thời gian còn lại tới các tầng có thể phối hợp và tránh tiếp tục khởi động công việc mới sau khi deadline không còn hữu ích.

### Ví dụ ngân sách cho lời gọi đọc ngắn

~~~text
Deadline client:           3000 ms
Khoảng đệm client:          200 ms
Gateway xử lý/định tuyến:   150 ms (giả định)
Giới hạn xử lý upstream:   2400 ms (minh họa)
Phần còn lại:              dành cho kết nối, mạng, truyền body và sai lệch
~~~

Đây không phải công thức cố định cho tất cả ứng dụng. Cần đo phân vị độ trễ thực tế, gồm **chờ connection pool, TLS, gateway queue, backend và đọc body**. Nếu nhiều request phụ được gọi tuần tự, chúng phải chia sẻ ngân sách còn lại; retry cũng phải nằm trong cùng deadline tổng.

## 4. Kịch bản quan trọng: gateway trả 504 sau khi backend đã commit

Giả sử hệ thống bán hàng gửi request tạo đơn:

~~~http
POST /v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Idempotency-Key: pos-order-20261127-157

{
  "customerId": "cus_104",
  "items": [
    { "sku": "SKU-RED-01", "quantity": 2 }
  ]
}
~~~

Một timeline có thể là:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API gateway
    participant O as Orders API
    participant D as Database
    C->>G: POST /v1/orders + idempotency key
    G->>O: Forward request
    O->>D: INSERT order ord_517
    D-->>O: COMMIT thành công
    Note over G: Upstream timeout ở 2,0 giây
    G-->>C: 504 Gateway Timeout
    O--xG: 201 Created đến sau giới hạn
    C->>G: Retry cùng key, cùng nội dung
    G->>O: Forward/replay theo chính sách
    O-->>G: Trả lại kết quả đơn ord_517
    G-->>C: Kết quả tương ứng với lần tạo ban đầu
~~~

Hệ thống client có thể thấy lỗi `504` mặc dù đơn `ord_517` đã tồn tại. Nếu gửi lại `POST` với một ID yêu cầu mới và backend không kiểm soát trùng, có thể tạo hai đơn.

**Hợp đồng API phải xử lý “kết quả không chắc chắn”.** Các cách phổ biến:

- **Idempotency key:** cùng khóa, cùng yêu cầu hợp lệ được xem như cùng một ý định nghiệp vụ trong phạm vi và thời hạn đã công bố.
- **Mã tham chiếu của client:** cho phép truy vấn yêu cầu đã gửi bằng một mã duy nhất thay vì tự tạo lại.
- **Endpoint đọc/đối soát:** tra cứu tài nguyên hoặc trạng thái tác vụ sau timeout.
- **Tác vụ bất đồng bộ có ID:** nếu công việc thường vượt timeout của gateway, trả `202 Accepted` cùng `Location` để theo dõi trạng thái thay vì giữ một request mở rất lâu.

Header `Idempotency-Key` trong ví dụ là một **quy ước hợp đồng ứng dụng**; việc nó có mặt không tự khiến gateway/backend chống trùng. Cần quy định ràng buộc duy nhất, thời gian lưu, cùng khóa khác payload và tính nhất quán khi lưu kết quả. Nếu gateway có chức năng retry `POST`, chính sách an toàn cũng phải dựa trên tính chất idempotent của thao tác và khả năng nhận diện trùng.

## 5. Gateway có thể biến một lần gọi của client thành nhiều lần gọi upstream

Một số proxy/gateway/service mesh được cấu hình để retry khi kết nối lỗi, khi upstream trả mã `5xx` hoặc khi timeout. Khi đó:

~~~text
Client gửi 1 request
     ↓
Gateway attempt 1 → backend A (timeout)
Gateway attempt 2 → backend B (thành công)
     ↓
Client nhận 1 response
~~~

Đối với client, đây là **một lần gọi**; đối với hệ thống backend, có thể là **hai lần thực thi handler**. Nếu backend A đã ghi dữ liệu trước khi mất phản hồi, backend B không thể tự biết đó là cùng một ý định nghiệp vụ nếu không có cơ chế dùng chung.

| Request | Gateway retry tự động? | Điều kiện cần cân nhắc |
| --- | --- | --- |
| `GET` đọc đơn | Có thể, trong giới hạn phù hợp | Kiểm soát deadline, tải và tính nhất quán giữa replica |
| `HEAD` | Có thể | Đảm bảo không tạo hiệu ứng nghiệp vụ ngoài hợp đồng |
| `PUT` thay thế tài nguyên | Về ngữ nghĩa idempotent | Kiểm tra điều kiện cập nhật, ETag và xung đột |
| `DELETE` | Về ngữ nghĩa idempotent | Các lần gọi có thể trả mã khác nhưng không nên tạo hiệu ứng lặp sai |
| `PATCH` | Không mặc định idempotent | Phụ thuộc dạng patch và điều kiện |
| `POST` tạo đơn/thanh toán | **Không mặc định an toàn** | Cần cơ chế chống trùng hoặc chính sách không retry tự động |

Một request `GET` idempotent về ngữ nghĩa HTTP vẫn có thể gây tải DB hoặc chi phí; retry ồ ạt có thể làm quá tải tăng thêm.

### Retry amplification

Nếu client, gateway và service mesh **đều thử tối đa 3 lần**, một request client có thể tạo tới `3 × 3 × 3 = 27` lượt thử ở tầng sâu trong tình huống xấu, chưa kể các lời gọi phụ. Đây là lý do phải xác định **tầng nào có quyền retry** và đặt retry budget, backoff, jitter, circuit breaker hoặc load shedding khi cần.

Timeout và retry không giải quyết được một hệ thống không có năng lực xử lý. Khi quá tải, cần giảm lượng công việc được nhận, giới hạn hàng đợi và phản hồi lỗi có cấu trúc để client điều tiết.

## 6. Đường dẫn và query có thể bị rewrite trước khi đến backend

Client có thể gọi URL công khai:

~~~http
GET /public/v1/orders/ord_517?include=items HTTP/1.1
Host: api.example.com
~~~

Gateway được cấu hình chuyển tiếp tới:

~~~http
GET /v1/orders/ord_517?include=items HTTP/1.1
Host: orders.internal.example
~~~

Đây là **hai request target khác nhau** ở hai hop, nhưng có thể cùng đại diện cho một tài nguyên trong hợp đồng công khai. Backend không nên tự xây URL public bằng cách ghép hostname nội bộ vào path do nó nhìn thấy.

### Các điểm cần kiểm tra khi rewrite

1. **Tiền tố và phiên bản:** gateway bỏ `/public`, chuyển `/v1` hoặc route theo tenant; phải giữ nguyên ngữ nghĩa công khai của API.
2. **Trailing slash:** `/orders` và `/orders/` có được xem như một địa chỉ hay redirect không?
3. **Chữ hoa/thường:** một số router phân biệt chữ hoa/thường; đừng thay ID theo thói quen lowercase nếu hợp đồng coi ID là case-sensitive.
4. **Percent-encoding:** `%2F`, `%2E`, `%25` có được bảo toàn hay bị giải mã trước khi route?
5. **Query:** proxy có sắp xếp lại, bỏ tham số lặp, đổi dấu `+` hay thay encoding không?
6. **Redirect và `Location`:** sau khi tạo tài nguyên, `Location` phải chỉ URI mà client thực sự có thể dùng.
7. **Signature/canonical request:** nếu request được ký theo method, path, query và header, một rewrite không được tính đến có thể làm chữ ký không khớp.

### Sai biệt `Location` sau khi tạo tài nguyên

Phản hồi không phù hợp với client bên ngoài:

~~~http
HTTP/1.1 201 Created
Location: http://orders-service.default.svc.cluster.local:8080/orders/ord_517
~~~

Địa chỉ nội bộ không dùng được từ mạng đối tác, đồng thời có thể để lộ cấu trúc hạ tầng. Một phản hồi công khai phù hợp với hợp đồng có thể là:

~~~http
HTTP/1.1 201 Created
Location: https://api.example.com/public/v1/orders/ord_517
~~~

Phía backend và gateway phải thống nhất ai chịu trách nhiệm tạo URI công khai và header nào đáng tin để xây chúng. Không tự suy ra scheme/host trực tiếp từ những header do client tùy ý cung cấp.

### Ký tự đặc biệt và nhất quán phân quyền

Một ví dụ có rủi ro:

~~~text
Request bên ngoài: /v1/files/%252e%252e%252fprivate
Gateway decode 1 lần: /v1/files/%2e%2e%2fprivate
Backend decode lần 2: /v1/files/../private
~~~

Nếu gateway kiểm tra quyền trên một đường dẫn còn ứng dụng thực thi trên đường dẫn sau giải mã, có thể phát sinh **route confusion, bypass phân quyền hoặc path traversal**. Hợp đồng cần có quy tắc serialize và parse thống nhất; bộ định tuyến, gateway và backend phải được kiểm tra cùng nhau. Dữ liệu nghiệp vụ nên dùng ID opaque khi có thể, tránh mang tên tệp hoặc đường dẫn tự do vào URI định danh.

## 7. Proxy thay đổi header và metadata quan sát được

Proxy/gateway thường bổ sung hoặc điều chỉnh header:

| Header/nhóm header | Công dụng phổ biến | Điều cần kiểm soát |
| --- | --- | --- |
| `Host` hoặc HTTP/2 `:authority` | Chỉ định host đích của request | Cần xác thực host hợp lệ; không xây URL từ host tùy ý |
| `Forwarded` | Chuẩn hóa thông tin về hop phía trước, ví dụ `for`, `proto`, `host` | Chỉ tin từ proxy đã được cấu hình tin cậy |
| `X-Forwarded-For` | Chuỗi địa chỉ IP qua các proxy theo quy ước phổ biến | Có thể bị client giả mạo nếu gateway không xử lý đúng |
| `X-Forwarded-Proto` | Scheme phía client, ví dụ `https` | Phải xác minh từ trusted proxy, tránh giả mạo |
| `X-Forwarded-Host` | Host ban đầu theo quy ước proxy | Dùng có kiểm soát để tránh open redirect hoặc host-header injection |
| `X-Request-Id`, `traceparent` | Liên kết log và trace qua nhiều thành phần | Có thể được tạo/chuẩn hóa ở edge; tránh để dữ liệu không tin cậy điều khiển log |
| `Authorization` | Thông tin xác thực của caller | Chỉ chuyển tiếp theo chính sách, không log token |
| `Idempotency-Key` | Nhận diện yêu cầu ghi lặp theo hợp đồng | Không làm mất hoặc thay đổi qua các hop khi retry |
| `Cache-Control`, `ETag`, `Vary` | Điều phối cache và conditional request | Phải giữ đúng ý nghĩa biểu diễn và quyền truy cập |

Một ví dụ request do gateway chuyển tiếp:

~~~http
GET /v1/orders/ord_517 HTTP/1.1
Host: orders.internal.example
Forwarded: for=198.51.100.22;proto=https;host=api.example.com
X-Request-Id: req_b5e7
Authorization: Bearer <access-token>
~~~

Địa chỉ `198.51.100.22` là một địa chỉ ví dụ, không phải người dùng thực. Trong chuỗi nhiều proxy, `Forwarded` hoặc `X-Forwarded-For` có thể có nhiều hop; hệ thống phải quy định **những hop nào đáng tin và cách chọn IP nguồn**.

### Không tin header chuyển tiếp do client tự gửi

Nếu người gọi có thể tự gửi:

~~~http
X-Forwarded-For: 127.0.0.1
X-Forwarded-Proto: https
X-Forwarded-Host: attacker.example
~~~

và ứng dụng tin những giá trị này như dữ liệu từ gateway, nó có thể xác định sai IP, scheme hoặc host. Điều đó ảnh hưởng đến rate limit, kiểm tra nguồn, tạo redirect, sinh URL tuyệt đối và bảo mật.

**Nguyên tắc:** proxy tại ranh giới tin cậy phải xóa, thay thế hoặc quản lý các header có thể bị giả mạo; backend chỉ tin metadata từ các hop được công nhận. Quy tắc này phải được áp dụng nhất quán, nhất là khi có nhiều gateway, CDN hoặc load balancer xếp tầng.

### Header hop-by-hop và end-to-end

Một số header điều khiển **kết nối giữa hai hop**, ví dụ `Connection` và các trường liên quan được chỉ định theo cơ chế HTTP/1.1. Proxy không được sao chép máy móc metadata hop-by-hop như thể nó là cam kết end-to-end. `Transfer-Encoding` và framing còn có quy tắc khác giữa HTTP/1.1 và HTTP/2.

Ngược lại, các header mang ý nghĩa nghiệp vụ và hợp đồng như `Content-Type`, `If-Match`, `Idempotency-Key` hoặc những header xác thực có liên quan phải được chuyển tiếp hoặc xử lý theo chính sách rõ ràng. Nếu một gateway vô tình bỏ `If-Match`, backend có thể chấp nhận cập nhật không đúng điều kiện mà client dự kiến.

## 8. TLS termination và ranh giới bảo mật

Đường truyền “client dùng HTTPS” không mặc nhiên có nghĩa backend cũng nhận request qua TLS. Có ít nhất ba lựa chọn:

~~~text
A. TLS passthrough
Client ==TLS==> Load balancer ==TLS==> Backend
                   (không giải mã HTTP ở LB L4)

B. TLS termination tại gateway
Client ==TLS==> Gateway --HTTP nội bộ--> Backend

C. TLS termination rồi re-encryption
Client ==TLS==> Gateway ==TLS / mTLS==> Backend
~~~

Lựa chọn phụ thuộc môi trường và chính sách bảo mật. Với B, đoạn gateway–backend dùng HTTP không mã hóa, nên cần đánh giá ranh giới mạng và mức độ tin cậy của hạ tầng. Với C, kết nối nội bộ có thể dùng TLS hoặc mTLS để xác thực dịch vụ.

### Những lỗi tích hợp dễ gặp

- Backend cho rằng request đến qua HTTP và xây redirect từ `http://...` dù client đang dùng HTTPS, gây redirect không phù hợp hoặc vòng lặp.
- Backend phụ thuộc trực tiếp vào IP kết nối là IP của gateway, rồi dùng nó để phân biệt người dùng cuối.
- Gateway kiểm tra token nhưng backend không kiểm tra quyền ở cấp tài nguyên: request tới `/orders/{id}` vẫn có thể đọc nhầm dữ liệu tenant khác nếu chính sách backend thiếu.
- Chứng chỉ TLS hết hạn, lỗi hostname hoặc cấu hình cipher ở một hop gây lỗi kết nối mà backend handler chưa được gọi.
- Gateway truyền thông tin nhận dạng nội bộ qua header mà phía ngoài có thể giả mạo nếu không có ranh giới tin cậy.

Trong API tích hợp, **xác thực caller**, **xác thực dịch vụ ở hop nội bộ** và **phân quyền trên tài nguyên** là các trách nhiệm khác nhau. Quy tắc đặt chúng ở đâu phải rõ; kiểm tra token một lần tại gateway không tự bảo đảm mọi backend đều an toàn trong mọi mô hình triển khai.

## 9. Cân bằng tải làm thay đổi replica mà request đi tới

Load balancer chọn nơi nhận lưu lượng từ nhiều backend có thể thay thế nhau:

~~~mermaid
flowchart LR
    C["Client"] --> LB["Load balancer"]
    LB --> A["Orders replica A"]
    LB --> B["Orders replica B"]
    LB --> D["Orders replica C"]
    A --> DB[("Shared data / state")]
    B --> DB
    D --> DB
~~~

Một request có thể đến replica A, request tiếp theo đến B. Client vẫn thấy cùng URI công khai `/v1/orders/ord_517`. Vì thế **hợp đồng API không nên phụ thuộc vào việc client luôn được định tuyến đến cùng một tiến trình**.

### Những hệ quả cần xử lý

- **Trạng thái phiên và dữ liệu:** nếu một replica lưu session hoặc kết quả job chỉ trong bộ nhớ cục bộ, request sau đến replica khác có thể không thấy. Nên dùng state được chia sẻ hoặc một chiến lược lưu trạng thái phân tán rõ ràng.
- **Cache mỗi replica:** replica A và B có thể có dữ liệu cũ/mới khác nhau. Nếu API cần read-after-write, phải định nghĩa cách đọc nhất quán.
- **Version không đồng nhất khi rollout:** trong giai đoạn triển khai cuốn chiếu, replica cũ và mới có thể cùng phục vụ; chúng phải tôn trọng cùng hợp đồng đang công bố.
- **Health check:** một replica được coi là khỏe ở mức TCP không nhất thiết đáp ứng tốt yêu cầu nghiệp vụ; cần health/readiness check phù hợp.
- **Connection draining:** khi rút replica khỏi vòng phục vụ, cần xử lý request đang chạy và kết nối lâu như SSE/WebSocket.
- **Sticky session:** có thể hữu ích trong vài hệ thống, nhưng không được ngầm giả định mọi yêu cầu tiếp theo đều quay về một replica; failover có thể phá vỡ tính bám dính.

### Ví dụ lỗi trạng thái tác vụ không chia sẻ

~~~text
POST /v1/export-jobs  → replica A → tạo job_91 chỉ trong RAM của A
GET  /v1/export-jobs/job_91 → replica B → 404
~~~

Client nhận `404` cho tác vụ mới tạo dù endpoint trả `202` hợp lệ trước đó. Cách sửa gốc là **lưu trạng thái job dùng chung** hoặc có kiến trúc phân vùng/định tuyến được công bố và đảm bảo tương thích. Chỉ thêm sticky session có thể che lỗi trong một thời gian nhưng không giải quyết được trường hợp A ngừng hoạt động.

### Health check ảnh hưởng đến status client

Nếu không còn upstream khỏe, load balancer/gateway có thể trả `503` hoặc lỗi khác theo triển khai. Nếu kết nối đang mở bị đóng khi replica rời cụm, client có thể gặp reset dù trước đó request vẫn xử lý bình thường. Những hiện tượng này cần được đưa vào chính sách retry và đối soát.

## 10. Proxy buffering thay đổi thời điểm client nhìn thấy dữ liệu

Một backend có thể gửi response sớm hoặc streaming từng phần, nhưng proxy được cấu hình **buffer** trước khi chuyển tiếp tới client. Điều này ảnh hưởng độ trễ quan sát được và cách client xử lý dữ liệu.

~~~text
Backend:  header → chunk 1 → chunk 2 → chunk 3
Proxy:    [       gom vào buffer        ] → gửi một lần
Client:                                      mới nhận dữ liệu
~~~

Hệ quả:

- **TTFB phía client** có thể lớn hơn nhiều so với thời điểm backend gửi headers.
- Server-Sent Events (SSE) có thể đến theo lô thay vì theo từng sự kiện; heartbeat không đến kịp và kết nối bị đóng do idle timeout.
- Với upload lớn, một proxy có thể đọc hết body rồi mới chuyển upstream; backend không thể xử lý upload theo luồng ngay từ đầu.
- Proxy có thể giới hạn kích thước body và trả `413 Content Too Large` trước khi backend xử lý, hoặc đặt giới hạn khác với backend.
- Khi proxy đã gửi headers cho client, lỗi xảy ra giữa body khó được đổi thành status code khác.

### SSE và long polling cần cấu hình phù hợp

Ví dụ SSE:

~~~http
GET /v1/jobs/job_91/events HTTP/1.1
Accept: text/event-stream
Authorization: Bearer <access-token>
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: 17
event: job.progress
data: {"jobId":"job_91","progressPercent":60}

id: 18
event: job.completed
data: {"jobId":"job_91","status":"completed"}

~~~

Nếu một proxy gom mọi đoạn dữ liệu trước khi chuyển tiếp, client có thể không thấy tiến độ cho đến khi kết nối đóng. Với SSE, cần kiểm tra **buffering, HTTP version, idle timeout, heartbeat, giới hạn kết nối và chính sách cache** ở từng hop.

**Long polling** cũng có thể bị timeout ở gateway trước khi server có cơ hội trả dữ liệu. Khi đó client sẽ liên tục nhận lỗi thay vì một phản hồi “chưa có thay đổi” hợp lệ. Thời hạn chờ của client, proxy và handler phải phối hợp theo mô hình tương tác đã chọn.

### WebSocket và gRPC qua proxy

- **WebSocket:** cần thiết lập nâng cấp giao thức hoặc cơ chế tương ứng được proxy hỗ trợ; không phải mọi gateway tuyến HTTP thường đều tự chuyển tiếp kết nối hai chiều.
- **gRPC:** phụ thuộc HTTP/2 và khả năng hỗ trợ stream/metadata/trailer của các hop; một gateway chuyển đổi gRPC sang JSON/HTTP cần được thiết kế rõ ràng.
- **HTTP/2 multiplexing:** nhiều stream cùng một kết nối; giới hạn stream hoặc reset stream khác với mất toàn bộ TCP connection.
- **Trailers:** nếu giao thức/ứng dụng dùng metadata cuối response, phải xác minh proxy hỗ trợ và chuyển tiếp đúng.

Khi client thấy “stream ngắt ngẫu nhiên sau 60 giây”, cần kiểm tra timeout/heartbeat của proxy và gateway trước khi kết luận backend có lỗi nghiệp vụ.

## 11. Cache ở CDN/proxy có thể khiến backend không được gọi

Một proxy hoặc CDN có thể lưu response và trả từ cache cho những request phù hợp. Điều này giúp giảm độ trễ và tải hệ thống nhưng có thể làm client nhận **dữ liệu cũ** hoặc, nếu cấu hình sai, **dữ liệu không thuộc quyền của mình**.

Ví dụ tài nguyên công khai:

~~~http
GET /v1/catalog/products/sku_17 HTTP/1.1
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-42"

{
  "id": "sku_17",
  "name": "Bình giữ nhiệt",
  "priceMinor": 250000
}
~~~

Với chính sách cache thích hợp, một lần gọi khác trong khoảng thời gian hiệu lực có thể được phục vụ ngay ở edge. **Chính xác khi nào cache được dùng** còn phụ thuộc request method, trạng thái, header, quy tắc cache key và các chính sách khác.

### Cache riêng tư và dữ liệu cần xác thực

Phản hồi đơn hàng thường chứa dữ liệu cá nhân hoặc dữ liệu theo quyền:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "id": "ord_517",
  "customerId": "cus_104",
  "status": "confirmed"
}
~~~

`private` cấm shared cache lưu response; `no-store` yêu cầu cache không lưu request/response theo quy tắc HTTP caching. Tùy mức nhạy cảm và nhu cầu hiệu năng, API có thể chọn chính sách ít hạn chế hơn kèm cơ chế kiểm soát phù hợp, nhưng **không được tùy tiện lưu chung dữ liệu có phân quyền của nhiều tenant**.

Cần kiểm tra những điểm thường bị bỏ qua:

1. **Cache key:** có xét đầy đủ host, path và query parameter ảnh hưởng đến nội dung không?
2. **Authorization/cookie:** cache có tránh chia sẻ dữ liệu từ request có thông tin xác thực giữa các người dùng không?
3. **`Vary`:** nội dung phụ thuộc `Accept-Language` hoặc header khác có được biểu diễn đúng trong key khi cần không?
4. **`ETag` và `If-None-Match`:** proxy có phản hồi `304 Not Modified` đúng với biểu diễn mà client đang giữ không?
5. **Invalidation:** sau khi cập nhật tài nguyên, bao lâu cache hết hạn hoặc được làm mới?
6. **Stale content:** API có cho phép phục vụ nội dung cũ khi origin gặp sự cố không; nếu có, dữ liệu nào được phép?
7. **Query normalization:** hai URL khác thứ tự tham số có thể được cache khác nhau; không được thay đổi ý nghĩa bộ lọc khi chuẩn hóa.

Một response cache hit có thể tạo ra `200 OK` mà không có log request tương ứng ở backend. Khi chẩn đoán, cần xem telemetry tại edge/cache cùng với telemetry của ứng dụng.

### Cache và trạng thái thanh toán/đơn hàng

Không dùng cùng chính sách cache dài cho danh mục công khai và trạng thái thanh toán cần độ chính xác cao. Nếu một API cam kết đọc lại trạng thái sau ghi, lớp cache phải tôn trọng cam kết đó bằng bypass, invalidation hoặc một cơ chế nhất quán tương đương. Nếu hợp đồng cho phép dữ liệu có độ trễ, cần công bố rõ khoảng trễ hoặc tính chất nhất quán.

## 12. API gateway có thể tạo lỗi mà backend không biết

Gateway thường thực thi các chính sách trước khi route:

~~~mermaid
flowchart TD
    R["Request đến gateway"] --> W{"WAF / schema kiểm tra?"}
    W -->|"Từ chối"| X["4xx từ gateway"]
    W -->|"Hợp lệ"| A{"Xác thực / quyền?"}
    A -->|"Không đạt"| Y["401/403"]
    A -->|"Đạt"| L{"Rate limit / quota?"}
    L -->|"Vượt giới hạn"| Z["429"]
    L -->|"Cho phép"| U{"Có upstream khỏe?"}
    U -->|"Không"| S["503 hoặc lỗi tương ứng"]
    U -->|"Có"| B["Chuyển tiếp backend"]
    B --> Q["Ứng dụng xử lý nghiệp vụ"]
~~~

Thứ tự kiểm tra là **minh họa**, có thể khác tùy kiến trúc. Một response `401` từ gateway có thể có body khác `401` từ backend nếu không thống nhất hợp đồng. Điều đó làm client phải viết nhiều nhánh phân tích lỗi cho cùng một tình huống.

### Chuẩn hóa lỗi tại biên

Một lỗi chuẩn theo `application/problem+json` có thể được dùng ở cả backend và gateway:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 15
X-Request-Id: req_6f2

{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMITED",
  "requestId": "req_6f2"
}
~~~

Các trường mở rộng `code` và `requestId` là quy ước của API ví dụ. Hợp đồng cần chỉ rõ lỗi có nguồn từ gateway hay backend **có cùng schema tối thiểu hay không**, và trường hợp nào kết nối hỏng trước khi nhận được bất kỳ body nào.

Dữ liệu phân loại giúp client:

- **`400` / `422`:** sửa request hoặc dữ liệu sai; không retry y nguyên liên tục.
- **`401`:** xử lý xác thực theo quy trình được hỗ trợ.
- **`403`:** kiểm tra quyền; không tăng tốc retry.
- **`404`:** kiểm tra tài nguyên/tenant và quy tắc che giấu thông tin.
- **`409` / `412`:** đọc lại trạng thái hoặc giải quyết xung đột.
- **`429`:** giảm tốc độ; xét `Retry-After` nếu có.
- **`502` / `503` / `504`:** đánh giá retry có giới hạn, kiểm tra an toàn của thao tác ghi và deadline còn lại.

**`408 Request Timeout`** theo ngữ nghĩa HTTP liên quan đến việc server không nhận request hoàn chỉnh kịp thời; không dùng nó như từ đồng nghĩa của `504`. Một số proxy ghi **`499`** cho trường hợp client đóng kết nối: đây là mã log theo triển khai, **không phải mã trạng thái HTTP chuẩn có thể mong đợi ở client**.

### Gateway có thể xử lý CORS và preflight

Với ứng dụng browser gọi cross-origin, request `OPTIONS` preflight có thể được gateway trả lời trước khi đi tới backend. Nếu cấu hình CORS không cho phép header `Authorization` hoặc `Idempotency-Key` mà client cần, browser có thể chặn lời gọi ngay cả khi endpoint backend đã được triển khai đúng.

CORS là cơ chế do browser thực thi; **không thay thế xác thực và phân quyền ở API**. Với client server-to-server, hành vi CORS của browser thường không áp dụng. Hợp đồng và cấu hình edge cần thống nhất những method/header nào được phép trong trường hợp browser là bên tiêu thụ.

## 13. Proxy có thể biến đổi representation và cách truyền body

Một phản hồi JSON qua proxy có thể được nén, chia chunk hoặc truyền dưới HTTP/2. Những biến đổi này ảnh hưởng đến thứ client nhận và cách giám sát:

- **`Content-Encoding: gzip`:** body trên mạng có thể là byte đã nén; thư viện HTTP có thể tự giải nén.
- **`Content-Length`:** nếu có, biểu diễn độ dài **byte của message content** theo quy tắc áp dụng; không phải số ký tự Unicode.
- **`Transfer-Encoding: chunked`:** cơ chế framing ở HTTP/1.1; không được bê nguyên sang HTTP/2.
- **Giới hạn body:** gateway có thể từ chối request lớn trước khi backend nhận.
- **Header normalization:** HTTP/2 có ràng buộc riêng, ví dụ tên header lowercase khi biểu diễn trên wire; ứng dụng không nên dựa vào kiểu chữ header.
- **Compression và bảo mật:** không nén hoặc xử lý dữ liệu nhạy cảm thiếu cân nhắc khi có khả năng kẻ tấn công tác động đến nội dung phản hồi; giới hạn kích thước sau giải nén để tránh quá tải.

Nếu một proxy đã gửi `200 OK` và bắt đầu truyền body rồi kết nối đứt, client có thể nhận **response chưa hoàn chỉnh**. Không thể bảo đảm đổi status ban đầu thành `500` sau khi headers đã được gửi. Client cần đọc đủ body và xác minh JSON/schema, checksum nếu phù hợp, trước khi coi một phản hồi quan trọng là thành công.

### Content-Type và chuyển đổi schema

Nếu gateway chuyển đổi SOAP/XML, gRPC hoặc định dạng nội bộ sang JSON công khai, hành vi cuối cùng phải nhất quán với hợp đồng bên ngoài:

- Tên trường và kiểu dữ liệu giữ đúng schema.
- Thông tin thời gian, số tiền và đơn vị không bị mất hoặc đổi ý nghĩa.
- Lỗi từ upstream được ánh xạ sang mã HTTP và mã lỗi ứng dụng đã công bố.
- Tài nguyên được nhận diện bằng ID/URI chuẩn, không lộ endpoint nội bộ.

Một gateway có khả năng chuyển đổi không bảo đảm bản dịch đúng; cần kiểm tra contract từ đầu ngoài tới backend.

## 14. Quan sát end-to-end: đo ở đâu để tìm nguyên nhân?

Một request qua nhiều hop tạo ra nhiều bản ghi thời gian và ID. Không nên dựa vào **một metric latency của backend** để giải thích toàn bộ trải nghiệm người dùng.

| Góc đo | Chỉ số cần xem | Điều suy ra được |
| --- | --- | --- |
| Client | Tổng thời gian, connect, TTFB, đọc body, timeout/reset | Thời gian người dùng thực sự chờ |
| CDN/edge | Cache hit/miss, WAF block, bytes, edge latency | Request có bị chặn hoặc phục vụ tại edge không |
| Load balancer | Upstream chọn, health, connection error, reset | Có lỗi phân phối hoặc rút replica không |
| Gateway | Route, auth result, rate limit, queue, upstream time, retry attempts | Có thay đổi/rút ngắn/hủy/retry request không |
| Backend | Handler latency, status, exception, commit ID | Ứng dụng đã xử lý đến đâu |
| Database/dependency | Query latency, timeout, transaction commit, dependency failures | Nguyên nhân chậm và hiệu ứng thực tế |
| Toàn hệ thống | Trace ID, correlation ID, event ID/idempotency key | Liên kết các bản ghi của cùng ý định nghiệp vụ |

### Phân biệt request ID, trace ID và ID nghiệp vụ

- **Request ID:** định danh một request qua biên HTTP hoặc một request được gateway ghi nhận.
- **Trace ID:** liên kết các span thuộc một tác vụ phân tán; cùng trace có thể chứa nhiều request/dependency.
- **Idempotency key:** nhận diện một ý định ghi của client theo phạm vi/TTL đã định nghĩa.
- **Order ID/job ID:** định danh **tài nguyên nghiệp vụ** lâu dài.
- **Event ID:** định danh một sự kiện để chống xử lý lặp và đối soát.

Không thay thế lẫn nhau các loại ID này. Một retry có thể có request ID mới nhưng **cùng idempotency key**; một tác vụ có thể gồm nhiều trace hoặc span; một order ID vẫn giữ qua nhiều request.

### Ví dụ log quan sát ở ba lớp

~~~json
{
  "client": {
    "requestId": "req_91",
    "method": "POST",
    "path": "/v1/orders",
    "elapsedMs": 2040,
    "observedStatus": 504
  },
  "gateway": {
    "requestId": "req_91",
    "route": "orders-create",
    "upstreamAttempts": 1,
    "upstreamTimeoutMs": 2000,
    "generatedStatus": 504
  },
  "backend": {
    "requestId": "req_91",
    "operation": "create-order",
    "committedOrderId": "ord_517",
    "finishedAfterMs": 2300
  }
}
~~~

Đây là **một bản ghi tổng hợp minh họa**, không phải schema log bắt buộc. Nó cho thấy vì sao frontend nhìn `504` nhưng backend đã tạo `ord_517`. Trong thực tế log từ ba lớp thường lưu riêng; cần correlation để ghép chúng theo thời gian và ranh giới tin cậy. Không ghi access token, payload chứa thông tin cá nhân hoặc idempotency key nhạy cảm nguyên văn vào log.

### Phân biệt latency server và latency client

Ví dụ backend đo handler `120 ms` nhưng client mất `900 ms`. Chênh lệch có thể do DNS, TLS handshake, chờ pool, proxy buffering, mạng, cache validation hoặc truyền body. Ngược lại, backend có thể đo xử lý `600 ms` nhưng client chỉ mất `20 ms` nhờ một response cache hit. **Chỉ so sánh các chỉ số cùng ngữ nghĩa và cùng phạm vi**.

## 15. Chiến lược kiểm thử để biết proxy/gateway có giữ đúng hợp đồng

Kiểm thử đơn vị của handler là cần thiết nhưng chưa đủ. Cần chạy qua đường vào công khai giống production hoặc môi trường có các chính sách trung gian tương đương, vì lỗi có thể phát sinh trước khi handler được gọi.

| Kịch bản | Thao tác thử | Kết quả cần xác minh |
| --- | --- | --- |
| Route và rewrite | Gọi URI public có path/query; kiểm tra route đến backend | Phương thức, tham số và ID được giữ đúng |
| Tạo tài nguyên | `POST` thành công, kiểm tra `Location` | URI có scheme/host/path công khai và đọc lại được |
| Timeout sau commit | Cố ý trì hoãn phản hồi sau khi ghi thành công | Client nhận lỗi nhưng có thể đối soát/không tạo trùng |
| Proxy retry | Kích hoạt lỗi tạm thời ở upstream | Số attempt được ghi; thao tác ghi không bị thực thi lặp sai |
| Mất kết nối giữa body | Cắt response sau headers | Client không coi JSON không hoàn chỉnh là thành công |
| Encoded slash/double decode | Thử `%2F`, `%252F`, `%2E%2E` | Gateway và router có hành vi thống nhất, không bypass quyền |
| Header forward giả mạo | Client tự gửi `X-Forwarded-For`/`Host` | Metadata client không vượt ranh giới tin cậy |
| Cache đa tenant | Cùng path với token hai tenant | Không rò dữ liệu chéo tenant |
| Cache revalidation | `If-None-Match` và ETag | `304`/`200` đúng biểu diễn theo điều kiện |
| Hết quota | Gửi vượt giới hạn theo client/tenant | `429` và retry policy thống nhất |
| Nhiều replica | Tạo job ở replica A, đọc tại B | Cùng tài nguyên, không phụ thuộc bộ nhớ replica |
| Rolling deployment | Dùng nhiều phiên bản backend đồng thời | Schema và lỗi giữ tương thích |
| SSE/long polling | Giữ kết nối và gửi heartbeat | Không bị buffer/ngắt ngoài chính sách; reconnect được |
| Browser CORS | Gửi preflight với header cần thiết | Gateway cho phép method/header đúng hợp đồng |
| Backend không khỏe | Loại mọi upstream khỏi pool | Lỗi client rõ và hệ thống hồi phục khi upstream khỏe |

Một số kiểm thử có thể cần công cụ tạo lỗi, môi trường staging và trace; bài toán không phải “bắt mọi proxy trả một mã duy nhất”, mà là **xác minh hành vi cuối cùng khớp hợp đồng đã công bố**.

### Kiểm thử thời gian chờ đúng vị trí

Nếu muốn chứng minh gateway tạo `504` sau giới hạn upstream, chỉ làm backend chậm **không đủ**: cần chắc client deadline dài hơn gateway timeout để client còn nhận được `504`. Nếu đặt client timeout ngắn hơn, quan sát sẽ là client timeout, và đó là kết quả hợp lý. Vì thế nên ghi rõ cấu hình thời gian của từng lớp trong kịch bản kiểm thử.

### Kiểm thử số lần xử lý nghiệp vụ

Khi thử retry, hãy kiểm tra **số tài nguyên được tạo trong cơ sở dữ liệu** và số sự kiện phát sinh, không chỉ xem client nhận một response thành công. Một cuộc gọi nhìn như thành công sau gateway retry vẫn có thể tạo hai bản ghi nếu không có idempotency đúng.

## 16. Thiết kế hợp đồng API khi biết có nhiều lớp trung gian

Với API tích hợp mới, có thể đi theo quy trình:

1. **Vẽ đường đi từ client đến hệ thống nguồn.** Ghi tên các hop có thể terminate TLS, rewrite URL, cache, retry, buffer, giới hạn tốc độ hoặc tạo lỗi.
2. **Chỉ định URI công khai và URI nội bộ.** ID tài nguyên/`Location` phải có nghĩa với client; chuyển đổi đường dẫn ở gateway là chi tiết triển khai đã được kiểm tra.
3. **Thiết kế xác thực và quyền.** Quy định token/scope, tenant, trusted proxy, policy ở gateway và kiểm tra quyền cuối cùng trên tài nguyên.
4. **Phân bổ deadline.** Mốc bắt đầu và kết thúc, timeout mỗi hop, phần ngân sách còn lại cho dependency, chính sách hủy.
5. **Chọn nơi retry.** Phân biệt thao tác đọc/ghi; áp dụng giới hạn attempts và backoff; có idempotency/đối soát cho thao tác tạo tài nguyên.
6. **Quy định cache và tính nhất quán.** Chỉ cache đối tượng phù hợp; không để CDN trả dữ liệu private sai người.
7. **Làm rõ streaming và body lớn.** Kiểm tra buffering, header, kích thước, timeout, flow control và khả năng resume.
8. **Chuẩn hóa lỗi và telemetry.** Client biết xử lý `429`, `502`, `503`, `504` và lỗi transport; request ID/trace ID được truyền hợp lệ.
9. **Kiểm thử qua entrypoint thật.** Đảm bảo bản dựng backend chạy đúng khi đi qua mọi hop, kể cả rolling deployment và health failover.
10. **Công bố giới hạn của hợp đồng.** Rate limit, timeout, độ mới dữ liệu, chiến lược retry, phiên bản API và hành vi khi lỗi ngoài ý muốn.

### Mẫu bảng trách nhiệm cho một API đơn hàng

| Trách nhiệm | Thành phần chịu trách nhiệm chính | Điều kiện phải giữ trong hợp đồng |
| --- | --- | --- |
| Xác thực access token từ bên ngoài | Gateway và/hoặc tầng xác thực tập trung | Không cho request thiếu quyền hợp lệ vào xử lý; backend có ngữ cảnh caller tin cậy |
| Phân quyền xem đơn | Orders service theo nguồn quyền đáng tin | Không rò dữ liệu của tài nguyên/tenant khác |
| Route `/v1/orders` | Gateway | Không đổi method, ID hoặc ý nghĩa query |
| Cấp ID đơn và chống tạo trùng | Orders service và kho lưu trạng thái | Cùng yêu cầu hợp lệ không tạo hai đơn trong phạm vi chống trùng |
| Timeout gọi upstream | Gateway | Có giới hạn và lỗi quan sát được được mô tả |
| Deadline tổng | Client, được truyền xuống các dịch vụ khi có thể | Client không chờ quá ngân sách; hiểu khả năng kết quả không chắc chắn |
| Cache danh mục công khai | CDN/gateway | Không ảnh hưởng dữ liệu private hoặc sai độ mới đã cam kết |
| Chuẩn hóa request ID | Edge/gateway | Có correlation giữa các hop, không tin header giả mạo |
| Health và phân phối replica | Load balancer | Replica rút ra không làm hỏng tính nhất quán tài nguyên |
| Theo dõi sự cố | Client + gateway + backend | Có log/metric/trace để phân biệt lỗi giao tiếp và hiệu ứng nghiệp vụ |

Bảng trách nhiệm phải phản ánh kiến trúc thực tế. Một gateway có thể kiểm tra phân quyền sâu nếu được cung cấp dữ liệu/quyền phù hợp, nhưng **việc kiểm tra ở edge không cho phép bỏ qua việc bảo vệ tài nguyên tại những ranh giới còn có thể bị gọi trực tiếp hoặc bị tin nhầm**.

## 17. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách hiểu đúng |
| --- | --- | --- |
| “Client nhận `504` nghĩa là backend chưa ghi dữ liệu” | Gateway có thể hết hạn sau khi backend commit | Tra cứu hoặc retry an toàn bằng idempotency key |
| “Proxy chỉ chuyển byte nên không ảnh hưởng API” | Có thể rewrite, cache, transform, buffer, retry và tạo lỗi | Kiểm tra hành vi qua toàn bộ chuỗi |
| “Backend log không thấy request nghĩa là client chưa gọi” | WAF, gateway hoặc cache có thể xử lý trước backend | Tra cứu edge/gateway và correlation ID |
| “Một request từ client luôn bằng một lần chạy handler” | Gateway/mesh có thể retry nhiều upstream | Ghi nhận attempts và chống hiệu ứng ghi lặp |
| “Có HTTPS từ client là toàn bộ các hop đều có TLS” | Gateway có thể terminate TLS | Xác định mã hóa/xác thực cho từng hop |
| “`X-Forwarded-For` luôn là IP thật” | Client có thể giả mạo header | Chỉ tin trusted proxy và chuỗi hop đúng |
| “Có load balancer thì sticky session luôn giữ nguyên” | Failover/rollout có thể đổi replica | Dùng state chia sẻ hoặc mô hình phân vùng rõ |
| “SSE chậm do backend gửi chậm” | Proxy có thể buffer và idle timeout | Kiểm tra từng hop và streaming config |
| “`200` nghĩa là client đã nhận đủ body” | Body có thể bị cắt giữa đường | Kiểm tra đọc/parse/integrity |
| “Cache hit lúc nào cũng là dữ liệu mới” | Cache có TTL, stale policy và invalidation | Công bố tính nhất quán và key phù hợp |
| “Mã lỗi nào cũng do backend tạo” | Gateway/WAF/LB có thể tạo lỗi trước ứng dụng | Chuẩn hóa lỗi và theo dõi nguồn |
| “Gateway có auth thì không cần kiểm tra quyền trên order” | Token hợp lệ chưa đủ quyền với từng ID | Phân quyền theo tài nguyên và tenant |
| “Đặt timeout cao là hết `504`” | Che giấu nghẽn, tăng tài nguyên giữ chờ | Đo nguyên nhân, chọn mô hình async nếu cần |
| “Đổi path nội bộ không ảnh hưởng gì đến client” | `Location`, redirect, chữ ký và cache key có thể đổi | Phân biệt URI public với URI upstream |

## 18. Checklist trước khi đưa API qua proxy/gateway/load balancer

- [ ] Đã mô tả các hop và vai trò L4/L7, CDN, WAF, gateway, service mesh nếu có.
- [ ] Public URI, host/scheme/path và quy tắc rewrite được kiểm chứng từ phía client.
- [ ] `Location`, redirect và các link trả ra không lộ địa chỉ upstream nội bộ.
- [ ] Header xác thực, điều kiện cập nhật, idempotency và correlation được xử lý đúng qua các hop.
- [ ] Không tin `Forwarded`/`X-Forwarded-*` do client tự cung cấp; có cấu hình trusted proxy.
- [ ] Có TLS/mTLS phù hợp ở ranh giới mạng cần bảo vệ.
- [ ] Rate limit, WAF, CORS và kiểm tra quyền không tạo lỗi trái hợp đồng.
- [ ] Timeout client, gateway, handler, dependency và streaming được phân biệt; có ngân sách deadline.
- [ ] Retry ở các tầng có chủ đích; thao tác ghi có phương án chống trùng/đối soát.
- [ ] Load balancer và rolling deployment không làm mất trạng thái tài nguyên khi đổi replica.
- [ ] Proxy buffering và idle timeout phù hợp với SSE, long polling, WebSocket hoặc gRPC nếu dùng.
- [ ] Cache key, TTL, `Cache-Control`, `ETag`, `Vary` và dữ liệu private được kiểm tra.
- [ ] Mã lỗi gateway/backend và lỗi mất kết nối được client xử lý an toàn.
- [ ] Log/metric/trace cho thấy cả request client, attempt upstream và kết quả nghiệp vụ.
- [ ] Có kiểm thử mất kết nối sau commit, 504, encoded path, cache đa tenant và failover.

## 19. Tự luyện qua các tình huống tích hợp

**Tình huống 1.** Gateway có upstream timeout 2 giây. Backend ghi đơn thành công sau 1,8 giây nhưng mất thêm 0,5 giây để gửi phản hồi. Client nhận `504`. Có nên tự gửi lại `POST` với khóa mới không?

**Gợi ý:** Không. Đơn có thể đã tồn tại. Dùng cùng idempotency key theo hợp đồng hoặc endpoint đối soát để xác định ID đơn đã tạo.

**Tình huống 2.** Client gọi `GET /v1/orders/ord_517` nhưng backend log không có request. Client vẫn nhận `200`. Đây chắc chắn là lỗi logging?

**Gợi ý:** Chưa chắc. Có thể response được phục vụ tại CDN/proxy cache. Cần xem cache policy và edge log; với dữ liệu đơn hàng có phân quyền phải xác minh cache không rò dữ liệu.

**Tình huống 3.** Một hệ thống sinh `Location: http://orders.internal:8080/orders/ord_517` sau khi gateway đã tạo route công khai `https://api.example.com/v1/orders`. Sai ở đâu?

**Gợi ý:** Backend hoặc gateway đang sinh URL theo địa chỉ upstream thay vì URI công khai. Cần thống nhất cách tạo/rewrite `Location` và xử lý trusted host/protocol.

**Tình huống 4.** Client gửi một `POST` duy nhất nhưng audit thấy backend nhận ba lần. Điều đó có nhất thiết là client tự gọi ba lần?

**Gợi ý:** Không. Gateway/mesh có thể retry. Kiểm tra telemetry của từng hop, request ID, attempt và idempotency key; phân định nơi thực hiện retry.

**Tình huống 5.** SSE hiển thị tiến độ cập nhật mỗi 30 giây một lần, nhưng log backend cho thấy phát bản tin mỗi giây. Có thể làm gì?

**Gợi ý:** Kiểm tra proxy buffering, HTTP stream flush, heartbeat, idle timeout và khả năng gửi từng chunk. Không thể kết luận backend xử lý chậm chỉ từ trải nghiệm client.

**Tình huống 6.** Replica A xử lý tạo job và trả `202` với ID `job_91`. Polling tiếp theo vào replica B nhận `404`. Điều gì cần thay đổi?

**Gợi ý:** Kiểm tra nơi lưu trạng thái job, replication/consistency và routing. Một job đã được công bố cần truy cập được qua URI chuẩn bất kể replica nào nhận request, trừ khi hợp đồng quy định khác một cách rõ ràng.

**Tình huống 7.** Gateway cho phép request có token hợp lệ đến endpoint `GET /organizations/org_b/orders/ord_901`, dù caller chỉ được cấp quyền cho `org_a`. Có phải do load balancer chọn sai replica không?

**Gợi ý:** Vấn đề cốt lõi là phân quyền theo tenant và từng đối tượng. Biết ID hoặc có token hợp lệ không đồng nghĩa có quyền với `org_b`. Backend và tầng chính sách phù hợp phải xác minh quan hệ quyền thực tế.

## Ghi nhớ

**Proxy, gateway và load balancer là những thành phần tham gia trực tiếp vào hành vi mà client quan sát được.** Chúng có thể thay đổi đường dẫn, header, kết nối, phản hồi, thời điểm nhận dữ liệu, cache, số lần gọi backend và mã lỗi. Khi một request lỗi, cần phân biệt **điều client nhận**, **điều các tầng trung gian đã làm** và **điều backend đã thực hiện trong nghiệp vụ**. Một hợp đồng API vững chắc phải có URI công khai ổn định, phân quyền theo tài nguyên, deadline và retry có kiểm soát, cách đối soát sau timeout, chính sách cache/streaming rõ ràng và khả năng truy vết từ đầu đến cuối.
