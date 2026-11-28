# Giảm dữ liệu nhạy cảm trong request, response, URL và log

## 1. Vấn đề: API hoạt động đúng vẫn có thể làm lộ dữ liệu

Một hệ thống thương mại điện tử kết nối với đối tác vận chuyển. Để tạo vận đơn, đối tác cần tên người nhận, điểm giao và số điện thoại liên lạc. Nhưng nếu API gửi kèm ngày sinh, lịch sử mua hàng, token đăng nhập và ghi toàn bộ HTTP request vào log, một giao dịch hợp lệ vẫn tạo ra **nhiều bản sao dữ liệu nhạy cảm ngoài mục đích cần thiết**.

Ví dụ một thiết kế không nên dùng:

~~~http
POST /v1/shipments?customerEmail=demo%40example.invalid&apiKey=<secret> HTTP/1.1
Host: shipping.example.net
Content-Type: application/json

{
  "customerId": "cus-501",
  "fullName": "Người nhận ví dụ",
  "phone": "+84-000-000-000",
  "address": "Địa chỉ minh họa",
  "dateOfBirth": "1990-01-01",
  "purchaseHistory": ["item-a", "item-b"],
  "internalRiskScore": 87
}
~~~

Mỗi thành phần mang một rủi ro:

- `apiKey` trong URL có thể xuất hiện tại access log, lịch sử truy cập, hệ thống proxy, phân tích lưu lượng hoặc công cụ giám sát.
- `customerEmail` trong query cũng dễ bị ghi lại dù người dùng không chủ động chia sẻ.
- `dateOfBirth`, `purchaseHistory` và `internalRiskScore` không được chứng minh là cần thiết để tạo vận đơn.
- Nếu đối tác phản hồi lại toàn bộ dữ liệu đó, hệ thống sẽ sinh thêm một bản sao ở chiều response.
- Nếu backend log body để “dễ debug”, các bản sao tiếp tục lan sang log storage, trace, dashboard và dịch vụ hỗ trợ.

**Mã trạng thái 201 Created không nói rằng giao dịch an toàn về quyền riêng tư.** API có thể chạy đúng giao thức, xác thực thành công, phân quyền đúng nhưng vẫn thu thập, truyền, lưu và hiển thị quá nhiều dữ liệu.

Bài này thuộc chương **“Phân quyền, cô lập dữ liệu và quyền riêng tư”** của module **INTEGRATION_API_FUNDAMENTALS**. Mục đích là thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, trong đó dữ liệu đi qua request, response, URL và log phải được giới hạn theo mục đích, phạm vi quyền và vòng đời.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân loại dữ liệu nhạy cảm trong API: **secret, credential, dữ liệu cá nhân, dữ liệu tài chính, định danh và dữ liệu kinh doanh nội bộ**.
2. Áp dụng nguyên tắc **data minimization** ở cả chiều request lẫn response.
3. Giải thích vì sao **path/query URL** đặc biệt không thích hợp để chứa token và nhiều thông tin nhạy cảm.
4. Thiết kế log, trace và thông báo lỗi **đủ quan sát nhưng không sao chép dữ liệu bí mật**.
5. Phân biệt **phân quyền**, **che/mặt nạ dữ liệu**, **mã hóa**, **pseudonymization** và **anonymization**.
6. Đưa quy tắc tối thiểu hóa dữ liệu vào OpenAPI, kiểm thử hợp đồng, bảo mật multi-tenant và vận hành.

## 2. Nguyên tắc nền tảng: chỉ xử lý dữ liệu cần cho mục đích đã xác định

**Data minimization** là việc giới hạn dữ liệu được thu thập, truyền, trả về, ghi log, lưu trữ và chia sẻ ở mức **phù hợp với mục đích cụ thể**.

Một cách đặt câu hỏi cho từng trường:

1. **Mục đích:** Chức năng nào thật sự cần trường này?
2. **Người nhận:** Service/role/tenant nào phải được xem giá trị này?
3. **Độ chi tiết:** Cần toàn bộ giá trị hay chỉ trạng thái/nhóm/tóm tắt?
4. **Thời điểm:** Cần lưu lâu hay chỉ xử lý trong một request?
5. **Vị trí:** Trường này cần ở body, metadata, URL hay log?
6. **Vòng đời:** Khi nào nó cần được xóa, làm mờ hoặc hết hiệu lực?
7. **Giải pháp thay thế:** Có thể dùng ID tham chiếu hoặc kết quả tính toán thay cho dữ liệu gốc không?

Ví dụ: đối tác vận chuyển cần **địa chỉ giao hàng tại thời điểm giao**, không có nghĩa họ cần **mọi địa chỉ cũ của khách hàng**. Bộ phận phân tích cần thống kê **số đơn theo vùng**, không nhất thiết cần họ tên và số điện thoại của từng người.

### 2.1. Minimize không phải “xóa hết dữ liệu”

Nếu cắt bỏ `deliveryAddress` khỏi request tạo vận đơn, đối tác có thể **không thực hiện được** nghiệp vụ. Giảm dữ liệu đúng là **giữ phần tối thiểu nhưng đủ** để chức năng hoạt động với độ chính xác cần thiết.

Điều này đòi hỏi thiết kế theo từng use case, không thể dùng một danh sách field được phép duy nhất cho mọi endpoint.

### 2.2. Những thứ không được đánh đồng

| Khái niệm | Giải quyết điều gì? | Có thay thế minimization không? |
| --- | --- | --- |
| **Authentication** | Xác minh bên gọi là ai | Không |
| **Authorization** | Kiểm tra bên gọi có quyền thao tác và xem tài nguyên/trường dữ liệu nào | Không; còn phải tránh trả dữ liệu thừa cho người có quyền |
| **Encryption** | Bảo vệ nội dung trước người không có khóa thích hợp | Không; người nhận có quyền giải mã vẫn có thể nhận dữ liệu không cần |
| **Masking** | Che một phần giá trị hiển thị | Không; bản gốc có thể vẫn được xử lý/lưu ở nơi khác |
| **Pseudonymization** | Thay định danh trực tiếp bằng mã có thể liên kết lại khi có thêm thông tin | Không; dữ liệu có thể vẫn có tính nhận diện |
| **Anonymization** | Loại bỏ khả năng nhận diện ở mức thực sự đủ mạnh cho ngữ cảnh sử dụng | Khó thực hiện; không được chỉ đổi tên cột rồi gọi là ẩn danh |
| **Data minimization** | Giới hạn lượng, độ chi tiết và vòng đời dữ liệu theo mục đích | Là nguyên tắc thiết kế độc lập cần phối hợp với các biện pháp trên |

**HTTPS là cần thiết nhưng không đủ**: nó giúp bảo vệ dữ liệu trên những đoạn kết nối có TLS, trong khi các service/proxy hợp lệ vẫn có thể đọc và ghi dữ liệu sau khi TLS kết thúc.

## 3. Nhận diện dữ liệu nhạy cảm trước khi thiết kế schema

Dữ liệu có thể nhạy cảm vì bản chất, cách kết hợp, quy định tổ chức hoặc khả năng liên kết với một người/tổ chức. Không chỉ những field tên `password` mới cần bảo vệ.

| Nhóm | Ví dụ | Rủi ro khi bị lan truyền |
| --- | --- | --- |
| **Credential/secret** | Password, API key, access token, refresh token, cookie phiên, private key | Chiếm quyền gọi API, giả mạo danh tính hoặc duy trì truy cập |
| **Định danh cá nhân trực tiếp** | Tên, email, điện thoại, số giấy tờ | Lộ thông tin, liên hệ ngoài ý muốn, mạo danh |
| **Định danh gián tiếp** | Customer ID, IP, device ID, stable subject ID, correlation ID có liên kết | Liên kết hồ sơ/hành vi khi kết hợp dữ liệu khác |
| **Tài chính/thanh toán** | Số tài khoản, dữ liệu thanh toán, lịch sử giao dịch | Lộ hoạt động tài chính, gian lận |
| **Vị trí và lịch trình** | Địa chỉ nhà, điểm đến, lịch giao nhận, tọa độ | Xâm phạm đời tư và an toàn cá nhân |
| **Sức khỏe hoặc dữ liệu đặc biệt** | Thông tin y tế và những thuộc tính nhạy cảm khác | Tác động nghiêm trọng tới cá nhân và nghĩa vụ tuân thủ |
| **Dữ liệu nội bộ doanh nghiệp** | Giá mua, công thức tính giá, đánh giá rủi ro, hợp đồng, mã vận hành | Rò rỉ bí mật thương mại hoặc quyết định nội bộ |
| **Dữ liệu kết hợp** | ID + timestamp + địa chỉ + hành vi | Có thể nhận diện lại dù từng trường nhìn riêng lẻ ít nhạy cảm |

**Phân loại phụ thuộc ngữ cảnh**. Một `orderId` có thể không cho biết gì với người ngoài, nhưng khi kết hợp với endpoint tra cứu công khai có thể làm lộ người mua và hàng đã đặt. Vì vậy định danh opaque vẫn cần kiểm tra quyền và chính sách log.

### 3.1. Xác định chủ sở hữu và nơi dữ liệu đi qua

Một API tích hợp thường có nhiều bên:

~~~text
Ứng dụng khách
    |
    v
CDN / API Gateway / WAF
    |
    v
Service xử lý nghiệp vụ
    |         \
    v          v
Database      Queue / Event bus
    |          |
    v          v
Analytics     Worker / Đối tác
    |
    v
Log / Trace / Dashboard / Hệ thống hỗ trợ
~~~

Mỗi nút có thể tạo bản sao mới. **Không thể bảo vệ quyền riêng tư chỉ bằng cách kiểm tra JSON response của service cuối**; cần quan sát cả đường đi của request, metadata và dữ liệu được sao chép qua middleware.

### 3.2. Lập “bảng kiểm kê field” cho mỗi API

| Field | Mục đích | Bên nhận được phép | Có xuất hiện trong log? | Thời hạn cần giữ |
| --- | --- | --- | --- | --- |
| `shipmentId` | Đối soát vận đơn | Client được quyền, vận chuyển | Chỉ nếu an toàn theo policy | Theo vòng đời nghiệp vụ |
| `recipientPhone` | Liên hệ giao hàng | Service giao vận và người có quyền | Không ghi giá trị nguyên | Theo chính sách giao nhận |
| `deliveryAddress` | Điều phối giao | Người xử lý đơn được phép | Không ghi nguyên văn | Theo quy tắc lưu trữ |
| `internalRiskScore` | Chống gian lận nội bộ | Dịch vụ/role nội bộ cụ thể | Metadata tổng hợp nếu cần | Theo policy riêng |
| `accessToken` | Xác thực quyền API | Chỉ thành phần xác minh | **Tuyệt đối không log raw** | Theo vòng đời token |
| `requestId` | Truy vết sự cố | Các hệ thống quan sát được phép | Có thể log sau đánh giá | Theo log retention |

Bảng là **mẫu ra quyết định**, không phải chính sách mặc định. Đơn vị lưu trữ, căn cứ xử lý dữ liệu và thời hạn thực tế phải do tổ chức xác định.

## 4. Threat model: dữ liệu có thể lộ từ đâu?

Để đánh giá một request/response, hãy xem xét ít nhất bốn đường lộ:

1. **Tiếp xúc ngoài ý muốn:** URL xuất hiện ở browser history, log của load balancer, công cụ giám sát hoặc trang phân tích.
2. **Vượt quyền:** người dùng đã xác thực nhưng đọc được trường của người/tenant khác.
3. **Tích lũy dữ liệu dư thừa:** nhiều hệ thống lưu bản sao chỉ để debug hoặc làm analytics, tăng mức độ hậu quả khi có sự cố.
4. **Tồn tại quá lâu:** dữ liệu không còn cần thiết nhưng vẫn ở log, backup, trace, snapshot hoặc môi trường thử nghiệm.

### 4.1. Một giao dịch có nhiều bề mặt dữ liệu

| Bề mặt | Ví dụ dữ liệu có thể lộ | Hành động thiết kế |
| --- | --- | --- |
| **URL path** | Email hoặc số giấy tờ trong định danh tuyến | Dùng opaque ID có kiểm tra quyền |
| **URL query** | Token, email, số điện thoại, nội dung tìm kiếm | Không đưa secret; cân nhắc lọc ít nhạy cảm, body ở nơi phù hợp |
| **Request headers** | `Authorization`, `Cookie`, API key | Bảo vệ, không log raw, tránh chuyển tiếp quá phạm vi |
| **Request body** | Địa chỉ, số điện thoại, dữ liệu thanh toán | Chỉ nhận field cần, kiểm tra schema và vòng đời |
| **Response body** | Trả dư thông tin khách hàng, trường nội bộ | Allowlist field, field-level authorization |
| **Response headers** | `Set-Cookie`, URL tạm có token, cache metadata | Không lộ token; đặt cache policy phù hợp |
| **Error response** | Echo input, SQL query, stack trace, credential | Mã lỗi ổn định, detail đã lọc |
| **Access/application logs** | Raw URL, header, body, exception context | Log cấu trúc theo danh sách cho phép |
| **Trace/metrics/analytics** | Span attributes, labels, user identifiers | Giới hạn metadata, cardinality và quyền truy cập |
| **Queue/backup/export** | Bản sao đầy đủ để phục vụ tác vụ phụ | Kiểm soát mục đích, encryption, retention và deletion |

Một request “chỉ đi trong mạng nội bộ” vẫn có các bề mặt trên. **Mạng nội bộ không thay cho kiểm soát quyền hoặc giảm dữ liệu**.

## 5. Tối thiểu hóa request body: yêu cầu đúng phần dữ liệu thật sự cần

Đối với `POST /v1/shipments`, thử so sánh hai payload.

**Không nên gửi mọi thứ chỉ vì hệ thống nguồn có sẵn:**

~~~json
{
  "orderId": "ord-501",
  "customerId": "cus-501",
  "customerName": "Người nhận ví dụ",
  "customerEmail": "demo@example.invalid",
  "phone": "+84-000-000-000",
  "address": "Địa chỉ minh họa",
  "birthDate": "1990-01-01",
  "pastOrders": ["ord-001", "ord-002"],
  "internalRiskScore": 87,
  "marketingPreferences": ["email", "sms"]
}
~~~

**Một hợp đồng giao hàng tối thiểu hơn:**

~~~json
{
  "externalOrderId": "ord-501",
  "recipient": {
    "displayName": "Người nhận ví dụ",
    "contactPhone": "+84-000-000-000",
    "deliveryAddress": "Địa chỉ minh họa"
  },
  "package": {
    "weightGrams": 1200
  }
}
~~~

Payload thứ hai **vẫn chứa dữ liệu cá nhân**, nhưng ít trường hơn và dễ xác định mục đích. Nếu hãng vận chuyển không cần `displayName` hoặc chỉ cần mã điểm giao nhận, có thể tiếp tục giảm.

### 5.1. Không dùng object nghiệp vụ nội bộ làm request DTO mặc định

Một object `Customer` trong database có thể gồm cả:

~~~text
Customer
  - internalId
  - fullName
  - phone
  - address
  - birthDate
  - paymentRiskScore
  - passwordHash
  - lastLoginIp
  - marketingConsent
~~~

Serialize toàn bộ entity sang JSON rồi gửi đối tác là **mass data exposure**. Dùng **request DTO/schema dành riêng cho use case** với allowlist những field bên nhận được phép và cần xử lý.

### 5.2. Từ chối field không được công bố

Nếu API chỉ chấp nhận `recipient` và `package`, gửi kèm `internalRiskScore` nên bị từ chối hoặc bị bỏ qua theo một chính sách được mô tả rõ. Với API cần kiểm soát chặt đầu vào, **từ chối unknown fields** giúp phát hiện client đang gửi dữ liệu thừa. Tuy nhiên, chính sách nghiêm có thể ảnh hưởng tương thích khi thêm field mới; cần thiết kế versioning và migration phù hợp.

**Không dùng dữ liệu dư để log “cho tiện”** ngay cả khi server không xử lý các field đó.

### 5.3. Dùng tham chiếu thay cho dữ liệu gốc khi phù hợp

Có thể truyền `deliveryAddressId` thay cho địa chỉ nguyên văn nếu đối tác có quyền và một cơ chế truy xuất hợp lệ để lấy địa chỉ khi cần. Nhưng **ID không tự biến dữ liệu thành vô hại**:

- Đối tác vẫn phải có quyền lấy dữ liệu đằng sau ID.
- ID không được đoán rồi dùng truy cập trái phép.
- Cần xác định thời hạn và phạm vi sử dụng.
- Nếu để đối tác gọi lại thêm API cho một dữ liệu vốn có thể truyền an toàn một lần, phải cân nhắc tăng độ phức tạp và độ tin cậy.

Minimization là **lựa chọn kiến trúc**, không chỉ đổi tên một trường.

## 6. Credentials trong request: header đúng chỗ nhưng vẫn cần bảo vệ

Một bearer access token thường được gửi qua header:

~~~http
GET /v1/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>
Accept: application/json
~~~

Đây là cách chuẩn phổ biến hơn so với đặt token ở query. Tuy nhiên, header `Authorization` **vẫn là dữ liệu nhạy cảm**: reverse proxy, APM agent hoặc HTTP client debug logging có thể ghi header nếu không cấu hình.

### 6.1. Những header cần kiểm soát chặt

- `Authorization`: bearer token, thông tin xác thực và các credential khác.
- `Cookie`: session ID, CSRF token hoặc dữ liệu phiên.
- `Set-Cookie`: có thể chứa session credential do server phát.
- `Proxy-Authorization`: thông tin xác thực dành cho proxy.
- Các header ứng dụng như `X-API-Key`, `X-Auth-Token` nếu thực sự dùng.

**Tên header tùy biến không làm credential an toàn hơn**. Một API key trong `X-API-Key` vẫn cần TLS, kiểm soát quyền, xoay vòng, bảo vệ tại rest và loại khỏi log.

### 6.2. Scope, audience và quyền tối thiểu

Một token dành cho API đọc đơn có thể chỉ cần:

~~~text
audience: orders-api
scope: orders:read
tenant: tenant-a
~~~

Đó là ví dụ ý niệm, không phải payload token chuẩn cho mọi hệ thống. Token không nên có quyền `orders:write`, `billing:admin` chỉ để dễ triển khai.

**Quyền tối thiểu giúp giảm tác động khi token lộ**, còn **tối thiểu hóa dữ liệu** giúp giảm nội dung có thể bị tiếp cận ngay cả khi request được phép. Hai nguyên tắc phải kết hợp.

### 6.3. Không chuyển tiếp token một cách vô điều kiện

Một service nhận token người dùng không được mặc định forward nguyên token đó sang mọi downstream service. Cần kiểm tra audience, scope, ranh giới tin cậy và dùng cơ chế token exchange/delegation phù hợp khi kiến trúc yêu cầu.

**Token hợp lệ cho Service A không tự hợp lệ cho Service B.** Forward tùy tiện làm tăng nơi chứa secret và tạo nguy cơ confused deputy.

## 7. URL path và query: nơi không nên đặt bí mật

Một URL có thể được sao chép và lưu ở nhiều lớp: lịch sử trình duyệt, bookmark, proxy/gateway access log, reverse proxy, APM, hệ thống analytics, công cụ báo lỗi, screenshot và các bước chuyển hướng.

### 7.1. Những URL nên tránh

~~~text
# Không nên: token nằm trong query
GET /v1/orders?access_token=<secret>

# Không nên: API key nằm trong query
GET /v1/orders?api_key=<secret>

# Không nên: email hoặc dữ liệu cá nhân trong path nếu không cần
GET /v1/customers/demo@example.invalid/orders

# Không nên: số giấy tờ và ngày sinh trong query
GET /v1/eligibility?idNumber=<identifier>&birthDate=1990-01-01

# Không nên: nội dung tìm kiếm nhạy cảm trong query công khai/log
GET /v1/search?q=<sensitive-free-text>
~~~

Percent-encoding **không phải mã hóa bảo mật**: `demo%40example.invalid` vẫn là email có thể giải mã; một token được URL-encode vẫn có thể sử dụng nếu bị lộ.

### 7.2. Thiết kế lại URI và transport

Thay vì:

~~~http
GET /v1/customers/demo@example.invalid/orders HTTP/1.1
~~~

có thể dùng:

~~~http
GET /v1/customers/cus-501/orders HTTP/1.1
Authorization: Bearer <access-token>
~~~

`cus-501` là ID minh họa. Định danh này vẫn có thể liên kết về người thật trong hệ thống; phải bảo vệ bằng **object-level authorization**, rate limit và chính sách log.

Nếu một truy vấn có dữ liệu nhạy cảm không phù hợp ở URL, có thể xây endpoint tìm kiếm với body:

~~~http
POST /v1/customers/search HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json

{
  "email": "demo@example.invalid"
}
~~~

Đây là **lựa chọn thiết kế hợp đồng**, không phải quy tắc rằng mọi dữ liệu cá nhân đều phải dùng POST. Body có thể tránh một số bề mặt URL nhưng **vẫn có thể bị log, thu thập hoặc chuyển đến downstream**, và POST khác GET về cache, retry và idempotency. Phải mô tả tác động đến giao tiếp hệ thống.

### 7.3. Query filter cũng có thể là dữ liệu cá nhân

Các trường như `phone`, `email`, `address`, `patientId` trong URL có thể trở thành thông tin nhận dạng. Ngay cả query `search=...` hoặc `filter=...` cũng có thể tiết lộ đời sống cá nhân tùy nội dung.

Nếu hệ thống thực sự cần một phần thông tin trong query, phải đánh giá độ nhạy, giới hạn quyền, cách ghi log và thời hạn lưu; không nên coi “GET không có body” là lý do được đưa mọi thứ vào URL.

### 7.4. Signed URL và URL tải tạm

Một **pre-signed URL** có thể chứa chữ ký/secret tạm trong query để tải file. Đây là một ngoại lệ có mục đích, nhưng **URL lúc đó là bearer credential**: ai nắm URL có thể thực hiện hành động trong giới hạn đã ký nếu không có cơ chế ràng buộc bổ sung.

Khi sử dụng:

- Giới hạn scope, object, method, thời hạn và quyền theo nhu cầu.
- Không ghi nguyên URL vào log/ticket/analytics nếu có thể tránh.
- Tránh gửi URL qua kênh không đáng tin hoặc nơi tự động preview.
- Cân nhắc cơ chế revocation hoặc phát hành lại khi có sự cố.
- Không cho rằng thời hạn ngắn giải quyết mọi rủi ro.

### 7.5. Referrer-Policy giúp giảm một phần rò rỉ, không thay thiết kế URL

Ứng dụng web có thể dùng `Referrer-Policy` thích hợp để giới hạn thông tin URL trong header `Referer` khi điều hướng. Nhưng nó **không xóa các bản sao đã tồn tại** ở access log, browser history hoặc analytics. Vì vậy **đừng đưa secret vào URL ngay từ đầu** vẫn là nguyên tắc tốt hơn.

## 8. Tối thiểu hóa response: không trả “toàn bộ entity” cho mọi client

Response có thể làm lộ dữ liệu ngay cả khi request hợp lệ và người dùng có quyền xem **một phần** tài nguyên.

Một API khách hàng không nên mặc định trả:

~~~json
{
  "id": "cus-501",
  "displayName": "Người dùng minh họa",
  "email": "demo@example.invalid",
  "phone": "+84-000-000-000",
  "birthDate": "1990-01-01",
  "passwordHash": "<never-return>",
  "internalRiskScore": 87,
  "deletedAt": null,
  "adminNotes": "Ghi chú nội bộ"
}
~~~

Ngay cả khi `passwordHash` bị che, **field này hoàn toàn không nên tồn tại trong public response schema**. Nên tạo response DTO riêng:

~~~json
{
  "id": "cus-501",
  "displayName": "Người dùng minh họa"
}
~~~

Nếu client có use case thật cần email, cung cấp theo **mức quyền và endpoint/phép chiếu** được kiểm soát, thay vì bật sẵn cho mọi response.

### 8.1. Object-level authorization và property-level authorization

Hai câu hỏi khác nhau:

1. **Bên gọi có được xem bản ghi `cus-501` không?** — object-level authorization.
2. **Nếu được xem, họ được nhận những field nào?** — property/field-level authorization.

| Bên gọi | Quyền xem bản ghi? | Các field có thể trả |
| --- | --- | --- |
| Khách hàng xem hồ sơ của chính mình | Có | Các trường hồ sơ phù hợp, sau kiểm tra quyền |
| Nhân viên giao hàng được phân công | Có với thông tin giao nhận phù hợp | Tên hiển thị, liên hệ giao hàng, địa chỉ giao |
| Nhân viên hỗ trợ thông thường | Có giới hạn | ID, trạng thái và dữ liệu đã che phù hợp |
| Bộ phận chống gian lận có quyền đặc biệt | Có theo nghiệp vụ | Một số trường đánh giá nội bộ được cấp phép |
| Người thuộc tenant khác | Không | Không trả bản ghi hoặc metadata trái quyền |

**Không đủ chỉ lọc bản ghi theo tenant rồi serialize mọi trường nội bộ.** Một đối tượng nằm trong đúng tenant vẫn có thể chứa field chỉ dành cho một role cụ thể.

### 8.2. Field selection không phải quyền

Một API hỗ trợ:

~~~text
GET /v1/customers/cus-501?fields=id,displayName,email
~~~

không được coi danh sách `fields` do client gửi là quyết định cấp quyền. Server vẫn phải kiểm tra từng field được phép trả; `fields=passwordHash` phải bị từ chối hoặc xử lý đúng chính sách, không trở thành cách vượt qua response DTO.

### 8.3. Default nên an toàn khi schema mở rộng

Nếu ngày mai entity nội bộ thêm field `fraudDecisionReason`, **response công khai không nên tự động xuất hiện field mới** chỉ vì serializer dùng `return entity`. Dùng allowlist/projection rõ ràng và review thay đổi schema có tác động quyền riêng tư.

Một thay đổi “chỉ thêm field, không phá API cũ” vẫn có thể là **sự cố bảo mật** nếu field đó chứa dữ liệu nhạy cảm.

## 9. Multi-tenant: cô lập dữ liệu trước khi trả item, count hoặc metadata

Một request như:

~~~http
GET /v1/tenants/tenant-a/orders/ord-501 HTTP/1.1
Authorization: Bearer <access-token>
~~~

phải được kiểm tra theo **identity + tenant + resource + action**. Client có thể tự đổi `tenant-a` thành `tenant-b`; server không được dựa vào đường dẫn mà bỏ qua phân quyền.

### 9.1. Cô lập ở mọi tầng dữ liệu

Ví dụ pseudocode:

~~~text
principal = authenticateAccessToken(request)
assert principal is permitted to read tenant-a

order = repository.findOrderByIdAndTenant(
  orderId = "ord-501",
  tenantId = "tenant-a"
)

assert principal may read this order
response = projectAllowedOrderFields(principal, order)
return response
~~~

**Đừng làm sai thứ tự** bằng cách tải đơn không kiểm soát tenant, serialize toàn bộ rồi mới lọc giao diện. Đặc biệt, dữ liệu từ service khác hoặc cache vẫn phải đi qua kiểm soát phù hợp.

### 9.2. Metadata cũng có thể rò rỉ

Một collection có `items: []` nhưng `totalCount: 15237` tính trên mọi tenant sẽ tiết lộ số bản ghi bên ngoài quyền của caller.

Tương tự:

- `hasNext` phải dựa trên tập kết quả **sau phân quyền**.
- `nextCursor` không được nhúng dữ liệu tenant khác theo cách lộ ra ngoài.
- Facet/filter summary như `statusCounts` phải tính trong phạm vi quyền.
- Thông báo lỗi không nên xác nhận tài nguyên của tenant khác có tồn tại nếu chính sách yêu cầu che giấu.

### 9.3. Không dùng masking thay authorization

Trả bản ghi của tenant B với `email="***"` cho user của tenant A vẫn có thể làm lộ **ID, trạng thái, số lượng, thời gian hoạt động hoặc sự tồn tại**. Masking không sửa lỗi object-level authorization.

## 10. Response header và cache: ngăn bản sao ngoài phạm vi

Một response chứa dữ liệu cá nhân có thể bị browser, CDN hoặc proxy cache nếu chính sách không phù hợp.

Ví dụ response có mục đích tránh lưu ở HTTP caches:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-7fa

{
  "id": "cus-501",
  "displayName": "Người dùng minh họa"
}
~~~

`Cache-Control: no-store` yêu cầu cache không lưu response theo quy tắc HTTP caching; nó **không thể bảo đảm dữ liệu không xuất hiện trong application logs, database, screenshot, browser memory hoặc công cụ quan sát khác**.

### 10.1. private và no-store khác nhau

| Chỉ thị | Ý nghĩa khái niệm | Khi xem xét |
| --- | --- | --- |
| `private` | Cache chia sẻ không được lưu response theo quy tắc phù hợp; private cache có thể lưu | Dữ liệu cá nhân có thể được phép cache tại thiết bị người dùng |
| `no-store` | Cache không được lưu request/response theo phạm vi chỉ thị | Dữ liệu nhạy cảm cần hạn chế cache mạnh hơn |
| `no-cache` | Có thể lưu nhưng không dùng lại nếu chưa xác thực theo quy tắc HTTP | Không đồng nghĩa cấm lưu |
| `max-age` | Chỉ freshness khi cache được phép sử dụng | Cần cân nhắc dữ liệu thay đổi/quyền bị thu hồi |
| `Vary` | Cache phân biệt representation theo các request headers chỉ định | Không thay cho phân quyền hoặc chính sách private/no-store |

**Authentication không tự bảo đảm an toàn cache** nếu triển khai gateway/CDN sai hoặc app dùng cơ chế cache riêng không đúng phạm vi.

### 10.2. Không chia sẻ cache giữa người dùng và tenant

Nếu `GET /v1/orders` trả dữ liệu theo access token, một cache key chỉ gồm path `/v1/orders` có thể phục vụ response của người A cho người B. Cache phải tuân thủ đầy đủ chính sách HTTP và cách phân vùng credential/tenant; với dữ liệu cá nhân, nhiều API lựa chọn **không cho shared cache**.

Không đưa raw access token vào cache key hiển thị/log chỉ để “phân biệt người dùng”. Dùng cơ chế cache an toàn và scope đúng thay vì nhân bản secret trong metadata.

### 10.3. Không lộ secret qua redirect và response headers

Header `Location` hoặc `Link` có thể mang URL. Nếu URL chứa token tạm, nó phải được bảo vệ như credential. Header `Set-Cookie` có thể chứa session ID; không ghi nguyên vào log và không đưa vào response của đối tượng không phù hợp.

## 11. Lỗi API cũng là một kênh lộ dữ liệu

Khi client gửi request sai, server có thể phản hồi bằng lỗi. Một thiết kế không an toàn là **echo toàn bộ body hoặc stack trace** để “giúp debug”.

**Không nên:**

~~~json
{
  "error": "Validation failed",
  "receivedRequest": {
    "email": "demo@example.invalid",
    "password": "<secret>",
    "paymentCard": "<sensitive-number>"
  },
  "sql": "SELECT ...",
  "stackTrace": "internal/module/path/..."
}
~~~

**Nên hướng đến lỗi có mã ổn định và dữ liệu tối thiểu:**

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-recipient",
  "title": "Thông tin người nhận không hợp lệ",
  "status": 422,
  "code": "INVALID_RECIPIENT",
  "invalidParams": [
    {
      "name": "recipient.contactPhone",
      "reason": "Không đúng định dạng đã công bố."
    }
  ],
  "requestId": "req-7fa"
}
~~~

`code`, `invalidParams` và `requestId` là **extension members do API định nghĩa**, không phải những field bắt buộc của RFC 9457.

### 11.1. Phản hồi lỗi nên có gì?

- **HTTP status** phù hợp với lỗi.
- **Mã lỗi ổn định** cho client phân nhánh.
- **Vị trí trường** cần sửa khi an toàn.
- **Thông điệp ngắn** giúp con người hiểu mà không echo dữ liệu bí mật.
- **Request ID** để hỗ trợ truy vết phía server.
- **Thông tin retry** khi có ý nghĩa, không tiết lộ quota/tài nguyên ngoài quyền.

### 11.2. Không tiết lộ sự tồn tại của tài nguyên ngoài quyền

Đối với `GET /v1/customers/cus-501`, server có thể cần trả **403 Forbidden** hoặc **404 Not Found** theo chính sách khi caller không có quyền. Đừng dùng nội dung lỗi như “Khách hàng này có 7 đơn, nhưng bạn không có quyền” vì nó rò rỉ thông tin.

### 11.3. Traceback chi tiết thuộc kênh vận hành có kiểm soát

Không gửi stack trace, đường dẫn máy chủ, biến môi trường, token hay nội dung request nguyên vẹn trong response lỗi. Đội vận hành vẫn có thể điều tra qua request ID và log **đã lọc** ở hệ thống được cấp quyền. Debug cần thiết không đồng nghĩa public response phải chứa chi tiết nội bộ.

## 12. Logging: đừng ghi request/response nguyên văn làm mặc định

Một middleware debug có thể được viết:

~~~text
log("request", request.method, request.url, request.headers, request.body)
log("response", response.status, response.headers, response.body)
~~~

Điều này có thể nhân bản **URL nhạy cảm, Authorization header, cookie, dữ liệu cá nhân và thông tin kinh doanh**. Vấn đề còn tệ hơn nếu log được chuyển sang dịch vụ bên thứ ba, có quyền truy cập rộng hoặc được giữ lâu hơn dữ liệu gốc.

### 12.1. Log có cấu trúc theo allowlist

Một event được thiết kế tốt hơn:

~~~json
{
  "event": "api.request.completed",
  "requestId": "req-7fa",
  "method": "POST",
  "routeTemplate": "/v1/shipments",
  "statusCode": 201,
  "durationMs": 124,
  "clientCategory": "partner",
  "responseBytes": 178,
  "outcome": "success"
}
~~~

Điểm cần lưu ý:

- `routeTemplate` là **mẫu route**, không phải raw URL chứa ID, email hoặc query.
- Không có raw Authorization, Cookie, Set-Cookie hoặc request/response body.
- `clientCategory` là nhãn phân loại, không phải token/ID bí mật.
- `requestId` cần được sinh/kiểm tra phù hợp, không dùng raw credential làm correlation ID.
- Ngay cả các field log ít nhạy cảm cũng có thể trở thành dữ liệu cá nhân khi kết hợp; cần kiểm soát mục đích, quyền và retention.

### 12.2. Allowlists tốt hơn blacklist đơn giản

**Blacklist** theo tên như `password`, `token`, `secret` dễ bỏ sót:

- Header tùy biến `X-Api-Key`.
- Field mới như `recoveryCode`, `paymentReference`, `sessionAssertion`.
- Giá trị bí mật nằm trong chuỗi lỗi hoặc URL.
- Dữ liệu nhạy cảm trong object lồng sâu hoặc mảng.
- Header không phân biệt chữ hoa/thường.

**Allowlist** định nghĩa những field được phép ghi log ngay từ đầu. Nếu cần thêm field cho điều tra, phải review mục đích, mức nhạy cảm và retention.

### 12.3. Tách application logs và security audit logs

**Application/operational logs** tập trung vào latency, status, dependency, request ID, error code.

**Audit/security logs** có thể cần ghi **ai làm gì, vào tài nguyên nào, kết quả gì** để đáp ứng nghiệp vụ và yêu cầu kiểm soát. Nhưng audit cũng phải tối thiểu hóa:

~~~json
{
  "event": "order.approval.denied",
  "actorReference": "usr-301",
  "resourceReference": "ord-501",
  "action": "approve",
  "outcome": "denied",
  "reasonCode": "INSUFFICIENT_PERMISSION",
  "requestId": "req-7fa"
}
~~~

Không cần lưu access token, mật khẩu hoặc toàn bộ nội dung đơn trong audit event. `actorReference` và `resourceReference` vẫn là dữ liệu có thể liên kết, phải được bảo vệ bằng quyền và vòng đời phù hợp.

## 13. Tracing và observability cũng phải tối thiểu hóa dữ liệu

Một hệ thống phân tán có thể ghi **traces**, metrics, profiling, error reports và dashboard ngoài log thông thường.

### 13.1. Trace attributes có nguy cơ vô tình sao chép dữ liệu

Không nên gắn raw URL, request body, full headers hoặc email vào mọi span. Các thuộc tính thường có ích hơn:

~~~text
http.request.method = POST
http.route = /v1/shipments
http.response.status_code = 422
error.type = INVALID_RECIPIENT
service.name = shipping-api
duration_ms = 124
~~~

Tên thuộc tính và quy ước có thể khác nhau theo công cụ observability; ví dụ chỉ minh họa thông tin **an toàn hơn raw body**. `http.route` nên là **route template** khi có, tránh dùng đường dẫn chứa dữ liệu cá nhân.

### 13.2. Baggage, correlation và propagation

Distributed tracing có thể truyền metadata giữa service qua headers. Không đưa email, token, số điện thoại hay toàn bộ user profile vào **baggage** chỉ vì nó dễ propagation; metadata đó có thể đi tới nhiều service và nhà cung cấp telemetry.

Một opaque correlation ID ngẫu nhiên và được xác thực đúng cách thường hữu ích hơn. Nhưng **ID vẫn có thể liên kết request theo người dùng**, vì vậy phải đánh giá quyền truy cập telemetry và thời hạn lưu.

### 13.3. Metrics labels và cardinality

Không nên dùng `customerEmail`, `phone`, `orderId` hoặc raw URL làm nhãn metric:

~~~text
# Không nên
api_requests_total{customerEmail="demo@example.invalid", path="/customers/demo@example.invalid"}

# Tốt hơn
api_requests_total{route="/v1/customers/{id}",status="200"}
~~~

Label có độ phân biệt quá cao còn gây vấn đề **high cardinality**, tăng chi phí metric storage và khả năng lộ dữ liệu qua dashboard.

### 13.4. Log từ thư viện và proxy phải được cấu hình

Dù code ứng dụng đã viết structured logger an toàn, thư viện HTTP, reverse proxy, API Gateway, WAF, service mesh và APM vẫn có thể tự log raw query/header/body. Phải review **từng điểm thu thập**, không chỉ file code handler chính.

## 14. Redaction, masking và pseudonymization: chọn đúng công cụ

### 14.1. Redaction là loại bỏ thông tin khỏi đầu ra

Ví dụ raw request chứa:

~~~json
{
  "email": "demo@example.invalid",
  "accessToken": "<secret>",
  "note": "Thông tin người dùng minh họa"
}
~~~

Một bản ghi đã lọc có thể là:

~~~json
{
  "email": "[REDACTED]",
  "accessToken": "[REDACTED]",
  "note": "[REDACTED]"
}
~~~

Tốt hơn nữa, nếu log không cần biết các field này tồn tại, **đừng log chúng ngay từ đầu**. Redaction là biện pháp giảm rủi ro, không phải giải pháp thay thế data minimization.

### 14.2. Masking là hiển thị một phần

Ví dụ giao diện hỗ trợ có thể hiển thị:

~~~json
{
  "phoneMasked": "***-***-1234"
}
~~~

Nhưng “bốn số cuối” vẫn có thể nhạy cảm khi kết hợp với dữ liệu khác. Chỉ dùng masking khi **người xem có quyền** và có mục đích nghiệp vụ cần đối chiếu. Không xem masking là kiểm soát quyền.

### 14.3. Hash thường chưa đủ cho dữ liệu có miền giá trị nhỏ

Một email, số điện thoại hoặc mã định danh nếu được hash trực tiếp bằng thuật toán công khai vẫn có thể bị **đoán từ từ điển** hoặc đối chiếu với giá trị phổ biến.

Nếu cần một khóa liên kết log ổn định mà không ghi raw ID, có thể cân nhắc **HMAC với khóa bí mật được bảo vệ và quản lý vòng đời** hoặc tokenization qua dịch vụ được cấp quyền. Nhưng giá trị pseudonymous vẫn có thể liên kết hành vi theo thời gian, nên **vẫn phải bảo vệ như dữ liệu nhạy cảm khi phù hợp**.

### 14.4. Anonymization không phải chỉ thay tên trường

Một dataset bỏ email nhưng giữ ngày sinh, mã vùng, giờ giao hàng và lịch sử mua có thể vẫn nhận diện được cá nhân qua kết hợp. Không gọi một dataset là ẩn danh chỉ vì đã thay `customerId` bằng `uuid`.

### 14.5. Phát hiện secret bằng mẫu không đủ để bảo vệ

Regex hoặc DLP scanner có thể phát hiện một số token/giá trị, nhưng không nhận ra mọi secret định dạng tùy biến. **Bắt đầu bằng schema và allowlist**, sau đó dùng redaction/scanning như các lớp phòng vệ bổ sung.

## 15. Giới hạn vòng đời: retention, deletion và phạm vi truy cập

Ngay cả dữ liệu cần thiết tại thời điểm xử lý cũng **không nhất thiết cần lưu mãi**.

### 15.1. Thiết kế retention theo mục đích

| Nơi lưu | Mục đích | Câu hỏi phải chốt |
| --- | --- | --- |
| Database nghiệp vụ | Thực hiện đơn/giao hàng | Giữ field nào, đến khi nào, căn cứ lưu trữ? |
| Application logs | Phát hiện lỗi và vận hành | Giữ mấy ngày; có log body/secret không? |
| Security audit logs | Kiểm soát hành động và điều tra | Ai xem được, retention và tính toàn vẹn thế nào? |
| Traces/APM | Điều tra hiệu năng | Sample bao nhiêu, những attribute nào được phép? |
| Event queue / dead-letter queue | Retry/đối soát | Payload có PII không, TTL/deletion như thế nào? |
| Data lake/analytics | Phân tích theo mục đích | Có thể aggregate/giảm chi tiết/ẩn danh đến mức nào? |
| Backup/snapshot | Phục hồi sự cố | Cách hết hạn/khôi phục/xử lý yêu cầu xóa? |
| Environment thử nghiệm | Kiểm thử hệ thống | Có dùng dữ liệu synthetic/anonymized đúng nghĩa không? |

**Retention phải được xác định theo loại dữ liệu, mục đích và nghĩa vụ áp dụng**, không phải chọn ngẫu nhiên “giữ log 365 ngày cho tiện”.

### 15.2. Quyền truy cập log và dữ liệu vận hành

Một kỹ sư vận hành có thể cần xem latency và mã lỗi, không nhất thiết cần xem địa chỉ giao hàng. Có thể phân tách vai trò cho audit, production support và security incident response; ghi lại việc truy cập tài liệu nhạy cảm khi thích hợp.

Log có thể được xuất sang nhà cung cấp thứ ba: cần review trách nhiệm, địa điểm lưu, quyền truy cập, chia sẻ và xóa dữ liệu trong giới hạn hợp đồng.

### 15.3. Xóa dữ liệu không dừng tại database chính

Một yêu cầu xóa/giảm lưu trữ dữ liệu có thể ảnh hưởng **cache, search index, event queue, backup, telemetry và bản sao đối tác**. Các bên cần thống nhất điều gì có thể được xóa, khi nào, theo cơ chế nào và những ngoại lệ lưu trữ hợp pháp nếu có.

Đây là vấn đề **data lifecycle**, không thể giải quyết bằng việc chỉ xóa một row trong bảng nguồn.

## 16. Schema và OpenAPI: biến minimization thành quy tắc kiểm thử được

Một API contract nên công bố chính xác **trường nào được nhận** và **trường nào được trả**, thay vì dùng chung một object nội bộ cho tất cả operation.

Ví dụ OpenAPI 3.1 rút gọn:

~~~yaml
openapi: 3.1.0
info:
  title: Shipment Integration API
  version: 1.0.0
paths:
  /v1/shipments:
    post:
      summary: Tạo vận đơn
      description: >
        Chỉ nhận thông tin giao hàng cần thiết.
        Không gửi token trong query hoặc log nguyên request body.
      security:
        - shipmentsOAuth: [shipments:write]
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CreateShipmentRequest'
      responses:
        "201":
          description: Đã tạo vận đơn
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ShipmentCreated'
        "422":
          description: Dữ liệu đầu vào không hợp lệ
components:
  securitySchemes:
    shipmentsOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://login.example.net/token
          scopes:
            shipments:write: Tạo vận đơn được phép
  schemas:
    CreateShipmentRequest:
      type: object
      additionalProperties: false
      required: [externalOrderId, recipient, package]
      properties:
        externalOrderId:
          type: string
        recipient:
          type: object
          additionalProperties: false
          required: [displayName, contactPhone, deliveryAddress]
          properties:
            displayName:
              type: string
            contactPhone:
              type: string
            deliveryAddress:
              type: string
        package:
          type: object
          additionalProperties: false
          required: [weightGrams]
          properties:
            weightGrams:
              type: integer
              minimum: 1
    ShipmentCreated:
      type: object
      additionalProperties: false
      required: [shipmentId, status]
      properties:
        shipmentId:
          type: string
        status:
          type: string
          enum: [CREATED, QUEUED]
~~~

Đây là **đặc tả học tập chưa đầy đủ**: token endpoint, scope và URI đều là ví dụ. Trong thực tế cần bổ sung error schema, quyền thực thi, quota, validation và dữ liệu bổ sung khi đã chứng minh mục đích.

### 16.1. readOnly và writeOnly không phải tường lửa

Trong OpenAPI/JSON Schema, các annotation như `readOnly` và `writeOnly` có thể diễn tả hướng dùng field trong request/response. Nhưng:

- `writeOnly: true` **không tự động ngăn runtime serialize** giá trị.
- `readOnly: true` **không tự cấp quyền** cho mọi caller đọc field.
- Một field không có trong schema **vẫn có thể bị lộ** nếu code trả toàn bộ ORM entity.

Cần **mapping response DTO, authorization và kiểm thử thực tế**, không chỉ đánh dấu annotation.

### 16.2. Field chính sách nhạy cảm không nên xuất hiện trong default response

Nếu có endpoint nội bộ thực sự cần `internalRiskScore`, hãy thiết kế response riêng và security policy chặt, không thêm field đó vào schema `ShipmentCreated` chung với lý do “khách nào không cần thì cứ bỏ qua”.

### 16.3. Query parameter cũng nằm trong API contract

OpenAPI cần mô tả path/query/headers và kiểm soát input. Ví dụ một filter `email` trên URL có thể là quyết định sai về dữ liệu dù OpenAPI hợp lệ. Review contract phải đánh giá **vị trí truyền dữ liệu**, không chỉ tính đúng cú pháp YAML.

## 17. Ví dụ xuyên suốt: từ request dư thừa đến luồng giao nhận tối thiểu

Giả sử hệ thống A bán hàng, hệ thống B nhận đơn giao vận, và hệ thống C là nơi lưu telemetry.

### 17.1. Luồng chưa tối ưu

~~~mermaid
flowchart TD
    A["A: Orders Service chứa hồ sơ đầy đủ"] -->|"POST: full customer object, token trong URL"| G["API Gateway"]
    G -->|"Raw URL, raw headers/body"| LOG["C: Log/APM"]
    G --> B["B: Shipping Service"]
    B -->|"201: echo toàn bộ thông tin khách"| A
    B -->|"Raw body lỗi"| LOG
~~~

Những điểm sai:

1. Dữ liệu từ hồ sơ nội bộ được gửi sang đối tác nhiều hơn nghiệp vụ cần.
2. Token được đưa vào URL, tăng cơ hội lộ qua log và telemetry.
3. Gateway ghi raw header và body.
4. Response echo toàn bộ dữ liệu đầu vào thay vì chỉ trả định danh và trạng thái vận đơn.
5. Lỗi có thể chứa lại thông tin cá nhân hoặc credential.

### 17.2. Luồng thiết kế lại

~~~mermaid
flowchart TD
    A["A: Orders Service"] -->|"DTO tối thiểu, Authorization header"| G["API Gateway"]
    G -->|"Route template, status, requestId"| OBS["C: Log/APM có allowlist"]
    G -->|"Request đã xác thực và giới hạn quyền"| B["B: Shipping Service"]
    B -->|"shipmentId + status"| A
    B -->|"Error code + requestId, không echo PII"| OBS
    B --> POLICY["Phân quyền, retention và xóa theo policy"]
~~~

Request minh họa:

~~~http
POST /v1/shipments HTTP/1.1
Host: shipping.example.net
Authorization: Bearer <access-token>
Content-Type: application/json
Accept: application/json
X-Request-Id: req-7fa

{
  "externalOrderId": "ord-501",
  "recipient": {
    "displayName": "Người nhận ví dụ",
    "contactPhone": "+84-000-000-000",
    "deliveryAddress": "Địa chỉ minh họa"
  },
  "package": {
    "weightGrams": 1200
  }
}
~~~

Response:

~~~http
HTTP/1.1 201 Created
Location: /v1/shipments/shp-901
Content-Type: application/json
Cache-Control: no-store
X-Request-Id: req-7fa

{
  "shipmentId": "shp-901",
  "status": "CREATED"
}
~~~

Log:

~~~json
{
  "event": "shipment.create.completed",
  "requestId": "req-7fa",
  "routeTemplate": "/v1/shipments",
  "statusCode": 201,
  "durationMs": 124,
  "outcome": "success"
}
~~~

**Không nên ghi raw `Authorization` hoặc raw `recipient` vào log**. B vẫn nhận đúng các trường cần giao hàng, nhưng A không trả thêm ngày sinh, lịch sử mua hay đánh giá rủi ro.

### 17.3. Bài học về tính cân bằng

Nếu B cần xác minh số điện thoại khi giao, có thể phải nhận số điện thoại thật. Không nên thay bằng `"***"` rồi khiến vận chuyển không hoạt động. Thay vào đó, bảo vệ số điện thoại bằng **mục đích rõ ràng, quyền giới hạn, truyền qua HTTPS, lưu trữ có kiểm soát và retention**.

Ở chiều ngược lại, A chỉ cần `shipmentId` và trạng thái để đối soát; không cần B echo lại thông tin liên hệ. Đây là sự **khác biệt giữa dữ liệu đầu vào cần thiết và dữ liệu đầu ra tối thiểu**.

## 18. Kiểm tra ở gateway, application và downstream

Một hệ thống có nhiều lớp kiểm soát:

~~~text
Client request
  |
  +-- Gateway: xác thực, giới hạn tải, không log raw secret
  |
  +-- Application: validation, mục đích, phân quyền object/field
  |
  +-- Repository: truy vấn tenant-scoped, projection đúng field
  |
  +-- Downstream: chỉ nhận dữ liệu theo hợp đồng riêng
  |
  +-- Response serializer: allowlist + cache policy
  |
  +-- Telemetry pipeline: structured allowlist, redaction, retention
~~~

**Defense in depth** là cần thiết, nhưng không được ỷ lại vào một lớp:

- Gateway có thể không biết đầy đủ quy tắc field-level authorization.
- Application có thể không kiểm soát access log của proxy.
- Serializer có thể trả field đúng nhưng message queue lại chứa full entity.
- Log pipeline có thể che `password` nhưng bỏ sót `refreshToken`.
- Client frontend có thể hiển thị ít field nhưng đã nhận toàn bộ dữ liệu và lưu trong browser memory.

### 18.1. Tối thiểu hóa càng sớm càng tốt

Nếu có thể, hãy **không thu thập dữ liệu không cần** ngay từ đầu. Nếu bắt buộc phải nhận, đừng sao chép vào nơi không cần. Redact ở collector cuối là lớp phòng vệ, nhưng dữ liệu có thể đã đi qua nhiều hệ thống trước đó.

### 18.2. Schema validation và size limits

Giới hạn số field, kích thước body, chiều sâu JSON và số phần tử danh sách. Điều này hỗ trợ cả **bảo vệ tài nguyên** lẫn giảm thu thập dư thừa, đặc biệt với payload có PII.

Không đồng nhất “request bị từ chối” với “request không bị log”; nhiều gateway có thể ghi request lỗi trước khi handler chạy. Hãy áp dụng policy bảo vệ ở ngay điểm ghi nhận telemetry.

## 19. Thử nghiệm bảo mật và quyền riêng tư của API

Một hợp đồng tốt cần có kiểm thử không chỉ “status đúng” mà còn **không lộ field** trên các bề mặt dữ liệu.

| Kiểm thử | Kết quả mong đợi |
| --- | --- |
| POST tạo vận đơn với DTO tối thiểu | Chỉ nhận/truyền field cần thiết |
| Request cố thêm `internalRiskScore` | Bị từ chối hoặc không được xử lý theo policy |
| Request đặt `access_token` trong query trái hợp đồng | Từ chối phương thức truyền không được hỗ trợ; không log raw token |
| Header `Authorization` chứa token | Không xuất hiện giá trị nguyên trong access/application logs |
| Response cho client thường | Không có `passwordHash`, secret, internal notes hoặc field nhạy cảm ngoài quyền |
| Response cho role có quyền đặc biệt | Chỉ trả trường được cấp phép theo mục đích |
| Caller tenant A yêu cầu bản ghi tenant B | Không trả item hoặc metadata trái quyền |
| GET collection có filter trái quyền | `totalCount`, `hasNext` không lộ bản ghi tenant khác |
| API trả lỗi validation | Không echo password, token, raw input hoặc stack trace |
| Proxy access log | Dùng route template/phân đoạn an toàn, không ghi raw query nhạy cảm |
| Trace span và baggage | Không chứa raw body, email, phone, token |
| Metrics labels | Không dùng stable user ID/email hoặc raw URL làm label |
| Cache của người dùng A | Không phục vụ bản riêng tư cho người dùng B |
| Thay đổi ORM entity thêm field mới | Response DTO công khai không tự thêm field |
| Thêm SDK telemetry | Không bật mặc định capture full request/response body |
| Debug mode production | Không làm lộ secret hoặc dữ liệu cá nhân |
| Hết retention | Log/trace/queue/snapshot hết hạn theo policy |
| Backup/restore | Quy trình xử lý dữ liệu đã xóa/giảm lưu trữ được mô tả |
| Cấp quyền hỗ trợ | Người không có quyền không xem raw dữ liệu trong dashboard |
| Rotate secret | Credential cũ bị hạn chế/thu hồi theo policy, không xuất hiện trong log |
| Signed URL hết hạn | Không còn cấp truy cập; URL không được lưu ngoài phạm vi |
| Đối tác downstream | Chỉ nhận field đã được hợp đồng và quyền cho phép |
| Error response đa tenant | Không xác nhận sự tồn tại của resource trái quyền qua detail |

### 19.1. Kiểm thử tự động theo allowlist

Pseudocode cho response:

~~~text
allowed = {"shipmentId", "status"}

response = POST /v1/shipments with valid request

assert response.status == 201
assert keys(response.json) == allowed
assert "passwordHash" not in response.body
assert "internalRiskScore" not in response.body
~~~

Pseudocode cho telemetry:

~~~text
invoke API with synthetic token and synthetic PII
collect test logs, traces and metrics emitted by every layer

assert syntheticToken is absent everywhere
assert syntheticPhone is absent everywhere
assert syntheticEmail is absent where not explicitly permitted
assert only allowlisted telemetry fields are present
~~~

Hãy dùng **dữ liệu tổng hợp (synthetic)** trong môi trường thử nghiệm, không đưa token/PII thật vào bộ test để rồi lại làm lộ qua báo cáo kiểm thử.

### 19.2. Kiểm thử cả negative case

Không chỉ test role được quyền mà còn test:

- Caller chưa đăng nhập.
- Caller có token hợp lệ nhưng sai tenant.
- Caller có quyền đọc object nhưng không được xem một field cụ thể.
- Request có field ngoài schema.
- Lỗi parse/validation.
- Timeout, 4xx, 5xx và exception.
- Service bật debug logging.
- Cache hit/miss và phản hồi stale.
- Export, batch, streaming và pagination.

Những đường lỗi thường là nơi dữ liệu bị echo hoặc log nguyên vẹn.

## 20. Trade-off: riêng tư, khả năng quan sát và hiệu năng

| Quyết định | Lợi ích | Chi phí/rủi ro cần cân nhắc |
| --- | --- | --- |
| **Không log body** | Giảm nguy cơ rò rỉ | Cần thiết kế error code, request ID và công cụ tái hiện an toàn |
| **Response DTO tối thiểu** | Ít dữ liệu chuyển/lưu | Client có thể cần endpoint bổ sung cho use case đặc biệt |
| **Tách endpoint theo role/use case** | Quyền rõ và dễ audit | Tăng số hợp đồng cần quản lý |
| **Không đặt PII trong URL** | Giảm nhiều đường lộ qua metadata | Có thể cần chuyển một số tìm kiếm sang POST với semantics khác |
| **Tối thiểu hóa claims trong token** | Giảm lộ danh tính nếu token bị xem | Có thể cần UserInfo hoặc API nội bộ để lấy thêm khi đủ quyền |
| **no-store cho dữ liệu nhạy cảm** | Hạn chế cache HTTP | Có thể tăng yêu cầu tới backend |
| **Pseudonymous correlation ID** | Điều tra được request mà không log email trực tiếp | Vẫn có thể liên kết hành vi, cần bảo vệ |
| **Retention ngắn** | Ít dữ liệu tồn tại lâu | Giảm thời gian điều tra; cần xác định policy thích hợp |
| **Masking tại giao diện hỗ trợ** | Giảm số người xem dữ liệu gốc | Không phù hợp cho những hành động thực sự cần giá trị đầy đủ |

**Thiết kế tốt không buộc phải chọn giữa “log hết” và “không thể điều tra”.** Có thể tăng khả năng quan sát qua status, error code, route template, timing, request ID và metadata đã được đánh giá, thay vì raw payload.

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Vì sao sai |
| --- | --- |
| “HTTPS thì có thể ghi toàn bộ payload vào log.” | TLS bảo vệ đoạn truyền, không bảo vệ bản sao log |
| “Dữ liệu trong request body không bao giờ bị lộ.” | Proxy, middleware, APM và debug có thể capture body |
| “Token trong query an toàn nếu URL dùng HTTPS.” | URL vẫn có thể xuất hiện ở log/history/analytics |
| “Percent-encode token là mã hóa bảo mật.” | Percent-encoding có thể giải mã đơn giản |
| “Chỉ password mới là dữ liệu nhạy cảm.” | Token, session cookie, địa chỉ, email, ID liên kết và dữ liệu nội bộ đều có thể nhạy cảm |
| “Đổi ID thành UUID là đã ẩn danh.” | UUID có thể liên kết về cá nhân và hỗ trợ tra cứu |
| “Hash email là hoàn toàn vô danh.” | Có thể bị đoán hoặc đối chiếu; cần xem khả năng liên kết |
| “Field đã mask thì không cần phân quyền.” | Metadata hoặc bản ghi vẫn có thể lộ ngoài quyền |
| “Một user thuộc đúng tenant được xem mọi field của tenant đó.” | Cần field-level authorization riêng |
| “Client không hiển thị field thì không tính là lộ.” | Nếu field đã nằm trong response, client đã nhận nó |
| “Response 200 là thành công về bảo mật.” | HTTP status không kiểm tra data minimization |
| “204/404 sẽ che được mọi dữ liệu.” | Headers, timing, count và lỗi có thể vẫn tiết lộ thông tin |
| “no-store bảo đảm không có bản sao ở bất cứ đâu.” | Chỉ thị cache không điều khiển mọi log/storage |
| “Application logger an toàn nghĩa là cả hệ thống an toàn.” | Proxy, WAF, APM, trace, crash reporter vẫn có thể capture |
| “Xóa dữ liệu trong DB là xóa mọi bản sao.” | Backup, queue, telemetry và đối tác có thể còn dữ liệu |
| “Audit cần ghi nguyên request để có bằng chứng.” | Có thể ghi actor, action, outcome, resource reference và request ID |
| “OpenAPI `writeOnly` tự ngăn lộ field.” | Cần serializer, kiểm tra quyền và test runtime |
| “Dữ liệu đã nén hoặc Base64 không thể đọc được.” | Nén và Base64 không phải encryption |
| “Signed URL không phải secret vì chỉ sống vài phút.” | Trong thời hạn hiệu lực, URL vẫn có thể cấp truy cập |
| “Redaction cuối pipeline đủ thay minimization.” | Bản gốc có thể đã đi qua nhiều hệ thống trước khi bị che |

## 22. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao không nên đưa `access_token` vào query mặc dù URL dùng HTTPS?

**Trả lời:** Vì URL có nhiều đường sao chép ngoài kết nối TLS như proxy access log, browser history, analytics và trace. Dùng phương thức truyền credential phù hợp, thường là `Authorization` header, và vẫn loại header này khỏi log.

**Câu 2.** Một API gửi response đủ 20 field, nhưng giao diện chỉ hiển thị 3. Đã tối thiểu hóa response chưa?

**Trả lời:** Chưa. Client đã nhận 20 field, tăng diện tích rủi ro. Cần response DTO/field projection theo mục đích và quyền, không dựa vào UI ẩn field.

**Câu 3.** `tenantId` trong URL có thay thế được việc kiểm tra quyền tenant không?

**Trả lời:** Không. Client có thể sửa URL. Server phải kiểm tra identity, tenant, resource và action ở tầng dữ liệu/ứng dụng.

**Câu 4.** Vì sao `Cache-Control: no-store` không đủ để đảm bảo dữ liệu không xuất hiện trong log?

**Trả lời:** `no-store` điều khiển hành vi HTTP cache theo phạm vi quy định, không điều khiển logging, crash reports, database hay telemetry tùy biến.

**Câu 5.** Log request body nguyên vẹn có giúp debug tốt hơn không?

**Trả lời:** Có thể giúp vài tình huống, nhưng tạo nguy cơ lộ dữ liệu lớn. Nên dùng structured logging theo allowlist, request ID, error code và dữ liệu synthetic để tái hiện; ngoại lệ debug nhạy cảm cần quy trình đặc biệt có kiểm soát.

**Câu 6.** Hash trực tiếp số điện thoại rồi ghi vào log có đủ để xem là dữ liệu ẩn danh không?

**Trả lời:** Không. Miền giá trị có thể bị đoán và hash có thể hỗ trợ liên kết. Pseudonymization/HMAC có thể giảm một số rủi ro nhưng vẫn cần quản lý dữ liệu và quyền.

**Câu 7.** Một response chỉ có `items: []` nhưng `totalCount` đếm dữ liệu của mọi tenant. Có rò rỉ không?

**Trả lời:** Có thể có. Metadata tổng cũng phải tính sau khi áp dụng filter và authorization đúng phạm vi.

**Câu 8.** `writeOnly: true` trong OpenAPI đã bảo đảm secret không xuất hiện trong response chưa?

**Trả lời:** Chưa. Đây là annotation hợp đồng; runtime phải kiểm soát serializer và kiểm thử field không được trả.

**Câu 9.** Nếu hãng vận chuyển thực sự cần số điện thoại, có nên thay bằng chuỗi mask để giảm dữ liệu?

**Trả lời:** Không nếu điều đó phá chức năng. Hãy chỉ truyền số điện thoại đúng lúc, đúng đối tác, qua kết nối an toàn và giới hạn quyền/retention.

**Câu 10.** Khi triển khai thay đổi logger, nên kiểm thử những nơi nào ngoài application log?

**Trả lời:** Gateway/proxy access logs, APM, distributed traces, metrics, WAF, queue, crash reports, dashboards và các nơi export/backup có thể chứa dữ liệu.

## 23. Checklist thiết kế API giảm dữ liệu nhạy cảm

- [ ] Đã xác định **mục đích xử lý** cho từng field trong request và response.
- [ ] Field được phân loại: secret/credential, dữ liệu cá nhân, dữ liệu nội bộ và dữ liệu có thể liên kết.
- [ ] Request body dùng **DTO theo use case**, không serialize toàn bộ entity nội bộ.
- [ ] Không nhận field thừa; unknown fields được xử lý theo policy rõ ràng.
- [ ] Token, API key và session credential **không xuất hiện trong URL/path/query** nếu không có cơ chế ngoại lệ có đánh giá.
- [ ] Header `Authorization`, `Cookie`, `Set-Cookie`, `X-API-Key` và các biến thể không bị ghi nguyên vào log.
- [ ] Bearer token có scope/audience/quyền tối thiểu và không được forward vô điều kiện.
- [ ] URL dùng opaque ID có kiểm tra quyền; không đưa email/số giấy tờ vào path khi không cần.
- [ ] Các search/filter chứa dữ liệu nhạy cảm được xem xét chuyển kênh hợp đồng thích hợp và bảo vệ log.
- [ ] Response dùng **allowlist field** và field-level authorization; không trả internal properties theo mặc định.
- [ ] Thay đổi ORM schema không tự mở rộng public response.
- [ ] Kiểm tra **object-level authorization** với tenant, user và từng resource.
- [ ] `totalCount`, `hasNext`, error detail, cursor và headers cũng được đánh giá rò rỉ.
- [ ] Có chính sách cache phù hợp: `private`, `no-store`, `Vary` khi cần; tránh shared cache rò rỉ.
- [ ] Error response dùng mã ổn định và thông tin tối thiểu, **không echo secret, raw payload hoặc stack trace**.
- [ ] Logging dùng **structured allowlist**, không raw body/headers/URL theo mặc định.
- [ ] Gateway, WAF, APM, tracing, metrics và crash reporting đều được cấu hình theo cùng chính sách.
- [ ] Metric labels và trace baggage không chứa định danh nhạy cảm hoặc giá trị cardinality cao.
- [ ] Redaction/masking/pseudonymization được dùng đúng mục đích, không bị nhầm với authorization.
- [ ] Dữ liệu và log có retention, quyền truy cập, quy trình deletion và kiểm soát bản sao/backup.
- [ ] Signed URL được coi là credential trong thời hạn hiệu lực; không chia sẻ hoặc lưu ngoài ý muốn.
- [ ] OpenAPI mô tả request/response DTO, security và validation; server thực thi chính sách thật.
- [ ] Kiểm thử âm tính cho tenant khác, field trái quyền, input thừa, lỗi validation và log leakage.
- [ ] Dùng synthetic secrets/PII trong test và xác minh chúng **không xuất hiện** ở telemetry.
- [ ] Thay đổi schema, log policy, provider quan sát hoặc đường truyền dữ liệu được review về quyền riêng tư và tương thích.

## 24. Ghi nhớ

**Bảo vệ dữ liệu nhạy cảm bắt đầu trước khi dữ liệu được truyền.** Hãy hỏi **ai cần giá trị nào, cho mục đích gì, ở vị trí nào và trong bao lâu**. Request chỉ chứa những trường nghiệp vụ cần thiết; response chỉ trả những field người gọi được phép và cần sử dụng; URL tránh secret và dữ liệu cá nhân không cần thiết; log/trace/metrics chỉ giữ metadata phục vụ quan sát theo chính sách.

**Phân quyền, cô lập tenant, mã hóa, masking và minimization là những lớp bảo vệ bổ sung cho nhau**, không thay thế nhau. HTTPS không bảo vệ một access log chứa token. `writeOnly` trong OpenAPI không thay kiểm soát serializer. Một mảng kết quả rỗng không đảm bảo count/cursor không rò rỉ dữ liệu. Một hệ thống không thể gọi là “không lưu thông tin nhạy cảm” nếu các bản sao còn nằm trong APM, queue hoặc backup.

Trong hợp đồng API tích hợp, cần thống nhất rõ **schema đầu vào/đầu ra, phạm vi quyền, cache policy, quy tắc error, dữ liệu được phép ghi log, retention và kiểm thử negative case**. Khi đó hệ thống mới vừa giao tiếp hiệu quả, vừa giảm nguy cơ rò rỉ và tác động khi có sự cố.

**Tài liệu tham khảo định hướng:** RFC 9110 (*HTTP Semantics*); RFC 9111 (*HTTP Caching*); RFC 6750 (*OAuth 2.0 Bearer Token Usage*); RFC 9457 (*Problem Details for HTTP APIs*); OpenAPI Specification 3.1; OWASP API Security Top 10 (đặc biệt object/property-level authorization); OWASP Logging Cheat Sheet; NIST Privacy Framework. Các endpoint, dữ liệu, ID, chính sách retention và quyền trong bài là ví dụ học tập, cần được xác nhận theo hệ thống, hợp đồng và yêu cầu tuân thủ thực tế.
