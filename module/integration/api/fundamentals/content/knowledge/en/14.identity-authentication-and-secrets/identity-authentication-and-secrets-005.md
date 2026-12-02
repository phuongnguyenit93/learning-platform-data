# mTLS và xác thực giữa các dịch vụ bằng chứng thư ở mức khái niệm

## 1. Vì sao gọi API nội bộ vẫn cần xác thực danh tính?

Một hệ thống bán hàng có hai dịch vụ:

- **Orders Service** nhận đơn và cần kiểm tra tồn kho.
- **Inventory Service** cung cấp `GET /v1/stock/{sku}` cho những hệ thống được phép.

Hai dịch vụ có thể chạy trong cùng cụm Kubernetes hoặc cùng mạng riêng. Nếu Inventory chỉ kiểm tra địa chỉ IP hoặc giả định “request đến từ mạng nội bộ thì đáng tin”, một workload bị xâm nhập trong mạng đó có thể giả danh Orders, gọi API và đọc dữ liệu không được phép. Ngược lại, Orders cũng có thể kết nối nhầm một endpoint được dựng lên để thu thập dữ liệu hoặc lấy token.

**Mutual TLS (mTLS)** giải quyết một phần quan trọng của vấn đề: trong kết nối TLS, **hai đầu cùng chứng minh danh tính bằng chứng thư và quyền sở hữu khóa riêng**, thay vì chỉ client xác minh server như TLS thông thường. Khi cấu hình và kiểm tra đúng, hai dịch vụ có một kênh truyền được mã hóa và một cơ sở để tin rằng đối tác kết nối là một danh tính đã được hệ thống cấp quyền tin cậy.

Tuy nhiên, **mTLS không tự quyết định dịch vụ nào được xem tồn kho, được tạo đơn hay được truy cập dữ liệu của khách**. Đó là bước **phân quyền** theo nghiệp vụ, cần được thiết kế bổ sung.

Bài thuộc chương **Danh tính, xác thực và thông tin bí mật** trong module `INTEGRATION_API_FUNDAMENTALS`. Mục tiêu của module là thiết kế API như hợp đồng giao tiếp giữa các hệ thống: từ request–response, HTTP và dữ liệu đến lỗi, bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Vì vậy, bài không dừng ở định nghĩa mTLS mà giải thích **mTLS tác động thế nào đến nơi đặt kiểm tra danh tính, luồng gọi API, cấu hình hạ tầng và vận hành chứng thư**.

Sau bài học, bạn có thể:

1. Phân biệt TLS xác thực server với mTLS xác thực cả hai đầu.
2. Giải thích vai trò của chứng thư X.509, CA, trust anchor, khóa riêng, SAN và chuỗi tin cậy.
3. Mô tả luồng bắt tay TLS ở **mức khái niệm** và vị trí kiểm tra chứng thư client.
4. Thiết kế ranh giới giữa **xác thực workload bằng mTLS** với **phân quyền API** và danh tính người dùng.
5. Đánh giá mTLS trực tiếp, qua gateway/proxy và qua service mesh.
6. Lập kế hoạch cấp phát, lưu khóa, gia hạn, thu hồi, giám sát và kiểm thử những lỗi phổ biến.

## 2. Trước hết phân biệt năm khái niệm

| Khái niệm | Câu hỏi được trả lời | Ví dụ |
|---|---|---|
| **Danh tính (identity)** | Đầu kết nối tự nhận hoặc được cấp danh tính nào? | `orders-service` thuộc môi trường production. |
| **Xác thực (authentication)** | Có bằng chứng hợp lệ cho danh tính đó không? | Client chứng minh sở hữu khóa riêng tương ứng chứng thư đã được tin cậy. |
| **Phân quyền (authorization)** | Danh tính đã xác thực có được thực hiện thao tác này không? | Orders được GET số lượng khả dụng; Reporting không được sửa tồn kho. |
| **Bảo mật kênh truyền (transport security)** | Bytes trên đường truyền có bị nghe lén/sửa trái phép không? | TLS cung cấp bảo mật và toàn vẹn cho phiên kết nối. |
| **Quản lý bí mật (secret management)** | Khóa riêng/chứng thư được tạo, lưu, phân phối và thay thế thế nào? | Workload dùng khóa riêng không được đưa vào image hoặc Git. |

Một kết nối mTLS thành công có thể chứng minh **workload A đang sở hữu một khóa riêng được liên kết với một danh tính được bên B chấp nhận**. Nó **không chứng minh người dùng cuối đã đồng ý** cho thao tác hoặc dữ liệu đầu vào thuộc tenant được phép. Việc nhận biết đúng những ranh giới này giúp thiết kế API không lẫn vai trò của network, workload và business identity.

## 3. TLS một chiều và mTLS khác nhau thế nào?

Khi truy cập một website HTTPS thông thường, client thường xác minh **chứng thư của server**: chứng thư có hợp lệ không, thuộc nguồn tin cậy không, danh tính server có khớp đích cần kết nối không. Client thường không cung cấp chứng thư riêng; website có thể xác thực người dùng bằng session cookie hoặc token sau khi kênh đã hình thành.

Với **mTLS**, ngoài việc client xác minh server, **server cũng yêu cầu và xác minh chứng thư client** trước khi chấp nhận giao tiếp ứng dụng theo chính sách.

| Tiêu chí | TLS xác thực server | mTLS |
|---|---|---|
| Chứng thư server | Có, client xác minh | Có, client xác minh |
| Chứng thư client | Không nhất thiết có | Có khi chính sách yêu cầu, server xác minh |
| Điều hai phía xác thực | Client xác thực server | Client xác thực server và server xác thực client |
| Mã hóa/toàn vẹn kết nối | Có | Có |
| Nhận biết workload gọi API | Cần cơ chế khác ở tầng ứng dụng nếu muốn | Có bằng chứng qua client certificate, nếu kiểm tra đúng |
| Phân quyền endpoint | Vẫn cần | Vẫn cần |
| Quản lý PKI | Thường phía server là chính | Cần quản lý chứng thư/khóa và tin cậy của **cả client lẫn server** |
| Hệ quả khi certificate hết hạn | Client không thể xác thực server | Một trong hai đầu có thể không xác thực được đầu kia |

**mTLS không phải một giao thức HTTP mới.** GET, POST, PATCH, status code và body JSON vẫn có ý nghĩa như trước; khác biệt nằm ở lớp bảo mật kết nối và thông tin danh tính mà hạ tầng/API có thể sử dụng.

## 4. Những thành phần tạo nên mTLS

### 4.1. Chứng thư số (certificate)

Trong hệ thống phổ biến, chứng thư **X.509** ràng buộc một **khóa công khai** với thông tin danh tính, giới hạn sử dụng và chữ ký của bên phát hành. Chứng thư thường chứa:

- **Subject** và/hoặc **Subject Alternative Name (SAN)**: các thông tin danh tính được dùng theo profile/policy.
- **Public key**: khóa công khai để thực hiện các phép chứng minh mật mã tương ứng.
- **Issuer**: tổ chức/CA đã phát hành.
- **Validity**: `notBefore`, `notAfter`.
- **Serial number** và chữ ký của bên phát hành.
- Các extension như **Key Usage**, **Extended Key Usage (EKU)**, Basic Constraints, Authority Key Identifier.

**Chứng thư không phải là khóa riêng.** Có thể công bố chứng thư theo nhu cầu, nhưng **khóa riêng tương ứng phải được bảo vệ nghiêm ngặt**. Nếu kẻ tấn công lấy được khóa riêng và có một chứng thư hợp lệ, họ có thể tìm cách giả danh workload trong thời gian thông tin đó còn được chấp nhận.

### 4.2. Khóa riêng và bằng chứng sở hữu

Workload giữ một **private key**. Khi bắt tay TLS, nó chứng minh rằng mình sở hữu khóa riêng khớp với public key trong chứng thư, thông qua các bước mật mã của phiên TLS. Khóa riêng **không được gửi qua mạng để chứng minh danh tính**.

Điều này khác việc hai service chia sẻ cùng một API key và chỉ cần gửi chuỗi bí mật đó trong một HTTP header. Với chứng thư khóa công khai, việc xác minh dựa trên khóa công khai, chữ ký chứng thư và các phép chứng minh sở hữu khóa riêng.

### 4.3. Certificate Authority (CA) và trust anchor

CA phát hành hoặc xác nhận các chứng thư theo chính sách. Một chuỗi có thể gồm:

```text
Root CA (trust anchor)
    └── Intermediate CA
          └── Leaf certificate của orders-service
```

Khi Inventory xác minh chứng thư Orders, nó cần xây dựng **đường tin cậy phù hợp** đến một trust anchor đã cấu hình và kiểm tra các điều kiện về thời hạn, chữ ký, mục đích sử dụng, danh tính và chính sách.

**Tin được CA chưa đủ để cho phép truy cập.** Một CA có thể phát hành chứng thư cho hàng trăm service. Nếu Inventory chấp nhận mọi chứng thư do CA đó cấp mà không kiểm tra danh tính và quyền, mọi workload cùng vùng tin cậy có thể trở thành “Orders” trên phương diện khả năng gọi API.

### 4.4. Server và client certificate đều có chính sách sử dụng

Thông thường chứng thư dùng để xác thực TLS server có **EKU `serverAuth`**, còn chứng thư dùng để xác thực TLS client có **EKU `clientAuth`** khi profile yêu cầu. Việc kiểm tra còn phụ thuộc vào X.509 profile và TLS implementation.

Không cấp một chứng thư có quyền sử dụng quá rộng chỉ để tiện vận hành. Chính sách chứng thư cần quy định **mục đích, thời hạn, tên workload, namespace/tenant, môi trường và nguồn phát hành** để giảm rủi ro nhầm vai trò.

## 5. Xác minh danh tính từ SAN: đừng chỉ kiểm tra “certificate có chữ ký đúng”

Giả sử Inventory kết nối tới tên công khai/nội bộ `inventory.svc.example.test`. Với DNS-based server identity, client cần kiểm tra chứng thư server có chứa danh tính DNS phù hợp trong **SAN**, theo quy tắc nhận diện dịch vụ và profile được sử dụng.

Đối với client certificate, server có thể sử dụng một định danh workload từ SAN, ví dụ:

```text
URI SAN:
spiffe://prod.example.test/ns/orders/sa/orders-api
```

Đây là ví dụ về **SPIFFE ID**: `spiffe://...` định danh một workload trong trust domain theo mô hình SPIFFE. Thư viện TLS thông thường **không tự hiểu hoặc tự cấp quyền cho mọi SPIFFE ID** chỉ vì chuỗi xuất hiện trong chứng thư. Cần cơ chế cấp phát workload identity, kiểm tra trust bundle và policy cho phép những identity cụ thể.

Một chính sách cho Inventory có thể là:

```text
Đối tác TLS được tin:
  CA/trust domain đã phê duyệt
  chứng thư còn hạn và có usage phù hợp
  SAN identity = spiffe://prod.example.test/ns/orders/sa/orders-api

Quyền API:
  GET /v1/stock/{sku}: cho phép theo role/policy
  POST /v1/stock-adjustments: không cho phép Orders theo policy ví dụ
```

Điểm cần nhớ:

- **Hostname/SAN của server:** xác minh đúng server mà client muốn gọi.
- **SAN hoặc danh tính của client:** xác minh workload đã được cấp chứng thư.
- **Authorization policy:** quyết định workload đó có được thực hiện hành động cụ thể.
- **Môi trường/trust domain:** không vô tình coi identity của `dev` tương đương `prod`.

Không nên dựa vào **Common Name (CN)** như một lối tắt phổ quát thay cho quy tắc xác minh SAN hiện đại. Các trường chứng thư phải được diễn giải theo profile và giao thức cụ thể.

## 6. Bắt tay mTLS ở mức khái niệm

Một kết nối từ Orders đến Inventory có thể được mô tả như sau:

```mermaid
sequenceDiagram
    participant O as Orders / TLS client
    participant I as Inventory / TLS server
    O->>I: Bắt đầu TLS, đề xuất phiên bản/cipher
    I-->>O: Tham số TLS + server certificate
    O->>O: Xác minh chain, server identity, usage, validity
    I-->>O: Yêu cầu client certificate theo chính sách
    O->>I: Client certificate + bằng chứng sở hữu private key
    I->>I: Xác minh chain, client identity, usage, validity
    O-->>I: Hoàn tất xác nhận handshake
    Note over O,I: Kênh TLS được xác lập nếu cả hai kiểm tra hợp lệ
    O->>I: GET /v1/stock/p_204
    I->>I: Áp dụng authorization theo workload và tác vụ
    I-->>O: 200 OK hoặc lỗi HTTP phù hợp
```

Đây là **sơ đồ khái niệm**, không biểu diễn chính xác thứ tự và tên của tất cả handshake messages trong TLS 1.2/TLS 1.3. Những phiên bản TLS có trình tự và cấu trúc thông điệp khác nhau, nhưng ý chính không đổi: hai đầu thỏa thuận kênh bảo mật và thực hiện kiểm tra danh tính đã cấu hình **trước khi xử lý request ứng dụng**.

### Tại mỗi đầu cần kiểm tra điều gì?

**Orders xác minh Inventory:**

1. Chứng thư server có đường tin cậy hợp lệ đến trust anchor được phép.
2. Thời hạn, thuật toán và mục đích sử dụng đáp ứng chính sách.
3. Server identity/SAN khớp chính xác dịch vụ dự định kết nối.
4. Chứng thư và đường tin cậy không bị từ chối bởi chính sách thu hồi/rủi ro đang áp dụng.
5. Không chấp nhận certificate sai chỉ vì dịch vụ đang ở mạng nội bộ.

**Inventory xác minh Orders:**

1. Client đã cung cấp chứng thư nếu endpoint yêu cầu mTLS.
2. Chứng thư client thuộc CA/trust domain được chấp nhận và có usage phù hợp.
3. Client chứng minh sở hữu private key.
4. Identity trong chứng thư nằm trong danh sách workload được phép kết nối.
5. Authorization sau xác thực kiểm tra quyền của Orders cho từng API, tenant và thao tác.

**Không bật `insecureSkipVerify` hoặc tương đương trong production** để né lỗi chứng thư. Bỏ kiểm tra server certificate có thể khiến client kết nối nhầm kẻ giả mạo, làm suy yếu mục tiêu cốt lõi của TLS.

## 7. Danh tính workload khác danh tính người dùng cuối

Một request có thể đi qua:

```mermaid
flowchart LR
    U[Người dùng] --> G[API Gateway]
    G --> O[Orders Service]
    O --> I[Inventory Service]
    O --> P[Payments Service]
```

Ở đây tồn tại ít nhất hai nhóm danh tính:

- **End-user identity:** người dùng đã đăng nhập, role, tenant hoặc quyền thực hiện thao tác.
- **Workload/service identity:** tiến trình hoặc dịch vụ nào đang thực hiện cuộc gọi giữa các thành phần.

mTLS giữa Orders và Inventory giúp Inventory xác thực rằng **caller là workload Orders được cấp danh tính tương ứng**, nhưng chưa chứng minh request được khởi tạo bởi người dùng nào hay người ấy có quyền mua hàng.

Một hệ thống có thể sử dụng thêm **access token** ở tầng HTTP để mang phạm vi quyền hoặc thông tin ủy quyền thích hợp. Inventory cần xác minh token theo thiết kế, tránh coi những trường do client tự gửi như `X-User-Id` là bằng chứng người dùng hợp lệ.

Ví dụ:

```http
GET /v1/stock/p_204 HTTP/1.1
Host: inventory.svc.example.test
Authorization: Bearer <access_token>
Accept: application/json
X-Request-Id: req_901
```

mTLS và `Authorization` không loại trừ nhau; chúng cung cấp những bằng chứng khác nhau nếu hệ thống triển khai đúng.

### Tránh nhầm “dịch vụ được tin” với “mọi hành động đều được phép”

Orders có thể được quyền **GET tồn kho khả dụng**, nhưng không có quyền **thay đổi số lượng thực tế**. Cơ chế phân quyền nên dựa trên identity được xác thực, thao tác, tài nguyên và bối cảnh nghiệp vụ, không chỉ `subject=Orders` rồi cho phép tất cả.

## 8. Chứng thư client có thể đại diện một instance hay cả workload?

Tùy cách thiết kế, các replica của Orders có thể:

- Mỗi instance có **khóa riêng và certificate riêng**, nhưng đều mang cùng danh tính workload đã được cấp.
- Có danh tính riêng từng instance để phục vụ audit/kiểm soát chi tiết.
- Dùng chứng thư ngắn hạn do nền tảng danh tính tự động cấp cho mỗi workload khi khởi chạy.

Không nên chia sẻ **một khóa riêng tĩnh dài hạn** cho mọi replica chỉ vì dễ cấu hình: rò khóa ở một nơi có thể ảnh hưởng cả nhóm. Đồng thời, không bắt ứng dụng gắn business logic vào serial number của leaf certificate khi ý nghĩa cần kiểm tra là danh tính logic của workload.

**Cần phân biệt:**

- **Certificate instance:** chứng thư/khóa cụ thể đang được trình bày.
- **Workload identity:** tên logic mà hệ thống tin cậy, ví dụ `orders-service` trong namespace xác định.
- **Authorized role:** tập thao tác mà identity được phép làm với Inventory.

Ba giá trị có thể liên quan nhưng không đồng nhất.

## 9. mTLS được triển khai ở đâu trong một kiến trúc API?

### 9.1. mTLS trực tiếp giữa hai ứng dụng

Ứng dụng Orders sở hữu TLS client và Inventory sở hữu TLS server. Mỗi bên trực tiếp quản lý trust store, certificate và policy.

```text
Orders application  ==mTLS==>  Inventory application
```

Ưu điểm: phạm vi bảo vệ dễ hiểu, định danh của kết nối có thể gắn trực tiếp với ứng dụng. Đánh đổi: mỗi ứng dụng phải cấu hình TLS, key, trust store và rotation chính xác; thư viện/runtime có thể khác nhau.

### 9.2. Gateway hoặc load balancer chấm dứt TLS

```text
Orders  ==mTLS==>  API Gateway  ==TLS/mTLS?==>  Inventory
```

Nếu gateway **terminate TLS**, Inventory không trực tiếp nhìn thấy chứng thư của Orders trên kết nối mới từ gateway, trừ khi hạ tầng chuyển tiếp identity một cách được bảo vệ và có hợp đồng. Kết nối thứ hai cần được bảo vệ theo chính sách riêng.

**Không gọi đây là “mTLS end-to-end” chỉ vì hop đầu có mTLS.** Hãy mô tả từng hop:

- Ai là TLS client/server ở từng kết nối?
- CA và certificate identity nào được kiểm tra?
- Identity của caller gốc được chuyển tiếp bằng cơ chế đáng tin nào?
- Inventory đang xác thực **gateway** hay **Orders**?
- Hop phía sau có chạy plaintext không, và rủi ro nào được chấp nhận?

### 9.3. Service mesh dùng sidecar hoặc proxy

Một số mesh quản lý kết nối mTLS **giữa các proxy/sidecar**, thay vì buộc ứng dụng tự giữ chứng thư.

```text
Orders app --local--> Orders proxy ==mTLS==> Inventory proxy --local--> Inventory app
```

Ưu điểm: chứng thư, rotation, xác thực workload và policy truyền tải có thể được vận hành thống nhất. Tuy nhiên:

- Đoạn **app → proxy** và **proxy → app** là một ranh giới riêng, có thể dùng local socket, plaintext hoặc cơ chế bảo vệ khác theo nền tảng.
- Inventory app có thể chỉ thấy kết nối từ proxy, không trực tiếp thực hiện TLS handshake với Orders.
- Nếu ứng dụng cần biết workload gốc, mesh phải cung cấp thông tin danh tính theo kênh đáng tin và policy phù hợp.
- Cấu hình **permissive mode**, bypass hoặc port không được bảo vệ có thể khiến kết nối không thực sự bắt buộc mTLS.

Có mesh không nghĩa mọi kết nối tự động đã an toàn. Phải kiểm thử đường đi thực tế, kể cả traffic ngoài mesh và các route ngoại lệ.

### 9.4. API Gateway phía Internet và mTLS nội bộ

Một người dùng bên ngoài có thể kết nối tới API Gateway bằng HTTPS thông thường và token/session; gateway kết nối nội bộ tới Orders bằng mTLS. Đây là hai hợp đồng khác nhau:

- **Người dùng ↔ Gateway:** authentication người dùng và API-level authorization.
- **Gateway ↔ Orders:** workload identity và authorization nội bộ.
- **Orders ↔ Inventory:** workload identity của Orders và quyền của dịch vụ.

Không bắt mọi trình duyệt của người dùng cung cấp client certificate chỉ vì tổ chức đã chọn mTLS nội bộ. Ngược lại, mTLS từ gateway đến service cũng không thay thế việc xác minh người dùng ở tầng ứng dụng.

## 10. Chứng thư do ai cấp và quản lý tin cậy như thế nào?

Một hệ thống mTLS cần **PKI (Public Key Infrastructure)** hoặc cơ chế danh tính workload tương đương để quản lý nguồn phát hành và trust.

Vòng đời cấp phát ở mức khái niệm:

```mermaid
flowchart TD
    A[Workload khởi chạy với bootstrap identity được xác thực] --> B[Đề nghị cấp certificate hoặc CSR]
    B --> C[Control plane/CA xác thực quyền yêu cầu identity]
    C --> D[Phát hành leaf certificate ngắn hạn theo policy]
    D --> E[Workload/proxy nạp cert, key và trust bundle]
    E --> F[Thiết lập mTLS và xác minh identity đối tác]
    F --> G[Giám sát hết hạn và gia hạn tự động]
    G --> H[Thay cert/key an toàn, duy trì kết nối]
    H --> I[Thu hồi/loại bỏ identity khi workload không còn được phép]
```

**Khâu quan trọng nhất không chỉ là ký CSR mà là xác minh quyền được mang danh tính.** Nếu một workload bất kỳ có thể yêu cầu CA cấp certificate mang SAN của Orders, hệ thống mất khả năng xác thực đáng tin dù thuật toán mật mã vẫn đúng.

### 10.1. Bootstrap identity

Trước khi có chứng thư, hệ thống cần một cách tin cậy để biết workload nào đang yêu cầu cấp. Ví dụ nền tảng có thể xác minh service account, node identity, attestation hoặc một cơ chế danh tính đã được cấu hình. Thiết kế phải ngăn một ứng dụng của tenant A tự xin chứng thư của tenant B.

### 10.2. CSR không phải chứng thư tự cấp quyền

CSR (Certificate Signing Request) thường chứa khóa công khai và thông tin được đề nghị. **Bản thân CSR không chứng minh caller được quyền mang identity đã đề nghị**. CA/control plane phải đối chiếu quyền với nguồn tin cậy, áp chính sách SAN, thời hạn, EKU và giới hạn của từng workload.

### 10.3. Trust bundle và phân tách môi trường

Client và server cần có **trust store/bundle** chứa trust anchors phù hợp. Nên tách rõ những vùng tin cậy như production, staging, development hoặc tenant nhạy cảm. Nếu dùng chung CA cho nhiều vùng, policy vẫn phải ngăn identity của vùng thấp được chấp nhận như identity của vùng cao.

Không import mọi root CA có thể tìm được “để khỏi lỗi”. Mở rộng trust store làm tăng số chứng thư có khả năng được chấp nhận và có thể tạo lỗ hổng khi policy identity quá rộng.

## 11. Quản lý khóa riêng như một bí mật quan trọng

Khóa riêng là bí mật có thể cho phép giả danh workload. Một số nguyên tắc:

- Tạo và bảo vệ khóa bằng cơ chế phù hợp môi trường; cân nhắc HSM/TPM/KMS hoặc key store không xuất khóa khi yêu cầu rủi ro cao.
- Không commit file `client.key`/`server.key` vào Git, Docker image, bài test hay file cấu hình công khai.
- Không in khóa riêng, bearer token, URL ký hoặc dữ liệu bí mật vào log/trace.
- Giới hạn process, user, filesystem permissions và runtime có thể đọc khóa.
- Sử dụng certificate/khóa có thời hạn và luân chuyển phù hợp, tránh phụ thuộc vào một khóa tĩnh nhiều năm.
- Thu hồi/xóa quyền truy cập khi workload bị gỡ hoặc bị nghi ngờ xâm nhập.
- Xác định cơ chế sao lưu và phục hồi phù hợp: sao lưu khóa có thể làm tăng bề mặt lộ bí mật; với khóa có thể cấp lại, đôi khi cấp mới an toàn hơn sao lưu tùy tiện.

File certificate **không phải private key**, nhưng vẫn có thể chứa thông tin về hostname/organization và cần quản lý phân phối theo yêu cầu. Nhất thiết bảo vệ private key, đồng thời kiểm soát sự thay thế chứng thư không hợp lệ.

## 12. Gia hạn và thay thế chứng thư không làm gián đoạn dịch vụ

Một certificate có `notAfter`; sau thời điểm đó, peer có thể từ chối nếu kiểm tra đúng. Do đó, cấp chứng thư không phải thao tác một lần.

Một chiến lược thực tế:

1. Chứng thư được cấp với thời hạn phù hợp chính sách; nên dùng **short-lived certificates** khi có nền tảng tự động hóa tốt.
2. Workload/proxy biết thời hạn và bắt đầu gia hạn **trước khi gần hết hạn**.
3. Cert/key mới được kiểm tra, nạp và thử với peer/trust bundle phù hợp.
4. Trong cửa sổ chuyển đổi, các trust anchors/intermediate cần thiết được phân phối có **khoảng chồng lấn có kiểm soát**.
5. Kết nối mới bắt đầu dùng chứng thư mới; kiểm tra tác động của kết nối đã duy trì trước đó.
6. Chứng thư cũ và key cũ được loại bỏ theo quy trình; giám sát lỗi handshake, các node chưa cập nhật và quyền truy cập.
7. Có phương án rollback **không mở lại certificate đã bị thu hồi vì lộ khóa**.

### Khác biệt giữa rotation leaf và rotation CA

- **Leaf rotation:** đổi chứng thư của workload, thường có thể thực hiện độc lập khi các bên còn tin cùng CA thích hợp.
- **Intermediate/root rotation:** đổi đường tin cậy; cần phân phối trust bundle, kiểm tra chain, quản lý overlap và tránh peer chỉ tin một phía.
- **Identity migration:** đổi chính danh tính được cấp trong SAN; đây có thể là thay đổi hợp đồng phân quyền, không chỉ thay bytes certificate.

Tự động gia hạn làm giảm thao tác tay nhưng **không được coi là hoàn hảo**. Cần cảnh báo thời hạn còn lại, tỉ lệ thành công gia hạn, lỗi nạp key, CA unavailable và thời gian đồng bộ trust bundle.

## 13. Thu hồi chứng thư và trường hợp khóa bị lộ

Nếu khóa riêng bị đánh cắp, hết hạn tự nhiên có thể quá chậm. Các kỹ thuật như CRL và OCSP tồn tại trong hệ sinh thái X.509, nhưng **khả năng và cách kiểm tra thu hồi phụ thuộc TLS stack, kiến trúc và chính sách triển khai**. Không mặc định mọi proxy/service mesh kiểm tra OCSP/CRL giống browser.

Các lựa chọn phòng vệ có thể kết hợp:

- Certificate ngắn hạn để giới hạn khoảng thời gian khóa bị lộ còn được chấp nhận.
- Cơ chế thu hồi/revoke nếu nền tảng hỗ trợ và việc xác minh được thực thi đúng.
- **Xóa hoặc thu hẹp authorization policy** cho danh tính bị nghi ngờ, không đợi hết hạn.
- Quay vòng certificate, key, trust bundle hoặc CA nếu cần, theo quy mô ảnh hưởng.
- Cô lập workload và kiểm tra xem kẻ tấn công đã dùng credential gọi API nào.
- Audit, correlation ID và metric để phát hiện hành vi bất thường.

**Không đồng nhất certificate validity với trustworthiness mãi mãi.** Một chứng thư còn hạn vẫn có thể phải bị từ chối vì bị thu hồi, thuộc identity không còn quyền hoặc CA đã bị mất tin cậy.

## 14. Xử lý lỗi: không phải mọi lỗi mTLS đều có HTTP status

Đây là khác biệt rất quan trọng khi thiết kế API. Một lỗi xác minh chứng thư có thể xảy ra **trước khi tồn tại HTTP request/response hợp lệ trên kết nối TLS**.

Ví dụ:

```text
Orders → Inventory: bắt đầu TLS handshake
Inventory: từ chối certificate client không được tin cậy
Kết quả: kết nối TLS thất bại; có thể không có HTTP/1.1 status nào
```

**Đừng viết trong hợp đồng rằng mọi lỗi client certificate đều phải trả `401 Unauthorized`.** Nếu TLS handshake bị từ chối, nhiều stack chỉ cung cấp lỗi kết nối hoặc TLS alert, không có JSON Problem Details ở HTTP.

### Phân biệt các lớp lỗi

| Tầng | Tình huống | Điều client có thể nhận |
|---|---|---|
| **Transport/TLS** | Server certificate sai SAN, CA không được tin, cert hết hạn, thiếu client cert bắt buộc | Lỗi TLS handshake/connection; thường **không có HTTP response**. |
| **Proxy/gateway** | Proxy kết nối mTLS đến upstream thất bại | Gateway có thể trả `502`/`503` cho client phía trước tùy chính sách. |
| **Application authorization** | mTLS đã thành công nhưng workload không được dùng operation | `403 Forbidden` nếu yêu cầu đã tới tầng HTTP và contract chọn phản hồi đó. |
| **Application authentication** | API còn yêu cầu token và token thiếu/sai | `401 Unauthorized` hoặc phản hồi xác thực phù hợp theo cơ chế áp dụng. |
| **Business validation** | Caller được phép nhưng mã SKU không hợp lệ | `400`/`422` tùy hợp đồng. |
| **Resource conflict** | Thay đổi tồn kho xung đột trạng thái hoặc version | `409`/`412` theo thiết kế. |

Nếu phía Orders chỉ thấy gateway trả `503`, nó chưa chắc biết Inventory tự từ chối chứng thư, hết năng lực xử lý hay mạng bị chia cắt. Cần **observability ở từng hop** để chẩn đoán thay vì suy đoán từ HTTP status duy nhất.

### Không retry vô hạn khi certificate sai

Lỗi như `certificate expired`, `unknown CA` hay SAN không khớp thường **không được khắc phục bằng cách gửi lại hàng nghìn lần**. Client cần lỗi phân loại, backoff/circuit breaking phù hợp và cảnh báo vận hành. Retry kết nối có thể hữu ích sau khi trust bundle/rotation đã được sửa, nhưng không biến lỗi cấu hình thành cơn bão lưu lượng.

## 15. mTLS và API authentication bằng token có thể kết hợp

Hệ thống service-to-service thường cân nhắc một hoặc nhiều phương án:

| Cơ chế | Điều thường chứng minh | Điểm mạnh | Giới hạn |
|---|---|---|---|
| **mTLS client certificate** | Workload/kết nối sở hữu khóa tương ứng một chứng thư được chấp nhận | Bảo vệ kênh, hai phía xác thực theo identity/policy | Cần PKI và lifecycle; không tự mang mọi quyền nghiệp vụ hoặc user context. |
| **Bearer access token** | Holder có token được issuer phát hành theo các claim/điều kiện được xác minh | Có thể mang audience, scope, subject, expiry | Token bị lộ có thể bị sử dụng ngoài ý định nếu không có cơ chế ràng buộc bảo vệ. |
| **API key** | Request trình bày một chuỗi bí mật do hệ thống cấp | Triển khai đơn giản trong một số kịch bản | Khó biểu diễn đầy đủ user/workload identity; key bị lộ có thể bị phát lại. |
| **Network allowlist** | Kết nối từ nguồn mạng được phép | Tầng phòng thủ bổ sung | IP/network không đồng nghĩa danh tính workload; dễ lỗi qua NAT/proxy. |

Ví dụ Inventory yêu cầu:

1. Kênh mTLS từ **workload Orders**.
2. Token có audience phù hợp **Inventory API**, scope được công bố và subject/user context hợp lệ theo chính sách.
3. Quyền truy cập SKU, tenant và method kiểm tra ở tầng ứng dụng.

Không phải hệ thống nào cũng cần cùng lúc tất cả các lớp; thiết kế phụ thuộc threat model. Nhưng **chứng thư client hợp lệ** không cho phép bỏ qua kiểm tra audience/scope của token khi API contract còn yêu cầu chúng.

### Token binding và mTLS

Có những cơ chế ràng buộc access token với một client certificate trong hệ sinh thái OAuth (ví dụ cơ chế *certificate-bound access token*). Đây là **một hợp đồng riêng** đòi các bên triển khai và kiểm tra ràng buộc; không phải mọi access token tự động được liên kết với mTLS chỉ vì request đi qua HTTPS.

## 16. Headers chuyển tiếp danh tính: đừng tin bất kỳ chuỗi nào ghi “đã xác thực”

Một proxy/service mesh đôi khi chuyển cho ứng dụng thông tin caller identity bằng header hoặc metadata nội bộ. Ví dụ có triển khai sử dụng `X-Forwarded-Client-Cert` hay một trường tương tự.

Nếu ứng dụng cho phép caller bên ngoài tự gửi:

```http
GET /v1/stock/p_204 HTTP/1.1
Host: inventory.svc.example.test
X-Forwarded-Client-Cert: "pretend-to-be-orders-service"
```

và dùng header đó như bằng chứng mTLS, kẻ tấn công có thể giả mạo danh tính chỉ bằng cách sửa HTTP header.

**Quy tắc an toàn:**

- Proxy ở ranh giới tin cậy phải **loại bỏ hoặc ghi đè** những header danh tính mà client không được phép đặt.
- Header/metadata mang identity phải chỉ được nhận từ **hop tin cậy**, qua kênh và policy bảo vệ.
- Ứng dụng cần biết identity là **identity của peer TLS trực tiếp** hay identity của caller gốc được proxy ủy quyền chuyển tiếp.
- Nếu hệ thống có nhiều proxy, phải định nghĩa rõ ai được phép xác nhận và ai được phép truyền identity.
- Không diễn giải tự do nội dung certificate/string header mà không có schema, kiểm tra và trust model.

**mTLS ở một hop không khiến những header tự khai ở hop khác trở thành đáng tin**. Đây là ranh giới bảo mật dễ bị bỏ sót khi chuyển từ kết nối trực tiếp sang kiến trúc gateway hoặc mesh.

## 17. Bảo mật trong mô hình zero trust và phân vùng mạng

“Zero trust” không có nghĩa bỏ mạng riêng, mà nghĩa **không tự cấp đặc quyền chỉ vì vị trí mạng**. mTLS là một thành phần để xác thực workload và bảo vệ kết nối, nhưng vẫn cần:

- Danh tính được cấp từ nguồn tin cậy và kiểm tra đúng ở mỗi ranh giới.
- Phân quyền tối thiểu theo service, method, resource, tenant và môi trường.
- Network segmentation, policy ingress/egress và giới hạn đường đi không cần thiết.
- Kiểm soát secrets, cập nhật phần mềm và khả năng phát hiện workload bị xâm nhập.
- Giám sát, audit và quy trình thu hồi quyền nhanh.
- Chính sách tách production khỏi development và các vùng độ nhạy khác nhau.

Nếu một workload thực sự bị xâm nhập và kẻ tấn công đang điều khiển tiến trình **đã có chứng thư hợp lệ**, mTLS không phân biệt được mọi request “do phần mềm hợp pháp” với request do kẻ tấn công phát từ chính workload đó. Đây là lý do authorization chi tiết, rate limit, phát hiện bất thường và quyền tối thiểu vẫn cần thiết.

### Đừng coi CA rộng là hệ thống phân quyền

Một CA chỉ cho biết theo chính sách phát hành nó đã ký chứng thư. Nếu server cho phép **mọi chứng thư cùng CA** truy cập API nhạy cảm, ranh giới bảo mật thực tế trở thành “mọi workload được CA cấp”. Nên kiểm tra danh tính cụ thể và nhóm được phép, chứ không chỉ xác nhận chuỗi ký.

## 18. Hiệu năng và độ tin cậy của mTLS

mTLS có thêm chi phí bắt tay và xác minh client certificate. Tuy nhiên, với kết nối được tái sử dụng, HTTP/2 hoặc connection pooling phù hợp, chi phí đó có thể được phân bổ cho nhiều request.

Các yếu tố cần cân nhắc:

- **Connection reuse/keep-alive:** tránh tạo handshake mới cho từng request nhỏ.
- **Pooling:** số lượng kết nối, giới hạn idle, tuổi thọ, thay đổi cert và chính sách balancing.
- **TLS versions/cipher suites:** dùng cấu hình hiện đại và thư viện được cập nhật; TLS 1.3 hoặc TLS 1.2 với cấu hình an toàn tùy hệ thống hỗ trợ.
- **Gia hạn chứng thư:** nạp certificate mới và kiểm thử các kết nối mới; đừng giả định phiên đang mở được đánh giá lại đầy đủ như handshake mới tại mọi thời điểm.
- **Session resumption:** có thể thay đổi đường bắt tay và kiểm tra; phải bảo đảm policy danh tính/thu hồi được thực thi theo yêu cầu triển khai.
- **Clock synchronization:** đồng hồ lệch có thể làm chứng thư bị coi là chưa có hiệu lực/hết hạn.
- **CA/control plane availability:** nếu việc cấp mới không hoạt động, workload mới hoặc cert hết hạn có thể không kết nối được.
- **Proxy hop count:** thêm proxy có thể tăng latency/điểm lỗi; cần đo bằng topology thật.

**Không nên loại bỏ xác minh chứng thư chỉ để giảm latency.** Đánh giá dựa trên p95/p99, handshake rate, CPU và connection reuse; tối ưu pooling/cấu hình trước khi đánh đổi mục tiêu bảo mật.

## 19. Một hợp đồng tích hợp Inventory API có mTLS

Giả sử Inventory API được gọi bởi Orders và Shipping, nhưng chỉ Orders được đọc toàn bộ khả dụng của các kho đã phân quyền; Shipping chỉ được xem những kho gắn với shipment cụ thể.

Một phần hợp đồng ở **mức khái niệm**:

| Hạng mục | Quy tắc ví dụ |
|---|---|
| **Public name phía service client** | `inventory.svc.example.test`; client xác minh DNS SAN theo policy. |
| **TLS** | Bắt buộc kênh TLS bảo mật và client certificate tại ranh giới đã định. |
| **Nguồn chứng thư** | Workload CA/trust bundle được cấp cho production. |
| **Orders identity** | `spiffe://prod.example.test/ns/orders/sa/orders-api`. |
| **Shipping identity** | `spiffe://prod.example.test/ns/shipping/sa/shipping-api`. |
| **API** | `GET /v1/stock/{sku}` trả `application/json`. |
| **Authorization** | Identity và phạm vi kho/tenant phải được kiểm tra ở tầng được chỉ định. |
| **Certificate lifecycle** | Tự động cấp/gia hạn, alert trước expiry, chính sách thu hồi. |
| **Failure semantics** | Lỗi handshake có thể không có HTTP status; authorization sau handshake có thể trả `403`. |
| **Observability** | Log identity đã xác minh, result, trace ID, không log private key hay token. |

### Ví dụ request sau khi kênh mTLS đã được thiết lập

```http
GET /v1/stock/p_204?warehouseId=warehouse_9 HTTP/1.1
Host: inventory.svc.example.test
Accept: application/json
X-Request-Id: req_901
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "sku": "p_204",
  "warehouseId": "warehouse_9",
  "availableQuantity": 34,
  "asOf": "2026-11-27T08:00:00Z"
}
```

Sự có mặt của `warehouseId` trong query **không tự cấp quyền** xem kho đó. Inventory phải kiểm tra workload identity/ủy quyền và bối cảnh tenant theo chính sách. Nếu cùng identity Orders được phép xem warehouse_9 nhưng không được xem warehouse_22, yêu cầu tới warehouse_22 phải bị chặn dù mTLS thành công.

### Nếu TLS hợp lệ nhưng thiếu quyền

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://inventory.example.test/problems/forbidden",
  "title": "Operation is not permitted",
  "status": 403,
  "detail": "The authenticated workload is not authorized for this resource."
}
```

Đây là **response HTTP ứng dụng** khi request đã qua TLS. Nó khác lỗi handshake, có thể xảy ra sớm hơn và không tạo HTTP response nào.

### Cẩn thận với endpoint health

Health probe, metrics, administrative endpoint và debug port có thể có quy tắc xác thực khác nhau. Nếu chúng bị mở ngoài mạng/mesh, caller có thể bypass mTLS của API chính. Mỗi đường đi phải có chính sách và phạm vi truy cập rõ, không mặc định “service đã bật mTLS” nghĩa mọi cổng đều được bảo vệ.

## 20. Quan sát vận hành và phân loại sự cố

Khi có sự cố mTLS, log chỉ ghi “connection refused” hoặc “503” thường không đủ. Cần phân loại theo hop và giai đoạn.

| Nhóm metric/log | Điều cần quan sát | Vấn đề có thể phát hiện |
|---|---|---|
| Handshake success/failure | Tỷ lệ thành công theo service và destination | Lỗi cert/trust/config sau triển khai. |
| Certificate expiry | Thời gian còn lại tới `notAfter` | Nguy cơ hết hạn hàng loạt. |
| Issuance/renewal | Số lần cấp/gia hạn thành công, độ trễ và lỗi | CA/control plane trục trặc. |
| Trust bundle distribution | Phiên bản bundle và tỷ lệ workload đã nhận | Chuyển đổi CA không đồng bộ. |
| Verified peer identity | Danh tính đã xác minh và policy decision | Cấp nhầm identity hoặc quyền quá rộng. |
| TLS alert/error category | `unknown_ca`, cert expired, identity mismatch, v.v. | Xác định tầng lỗi thay vì đoán từ 503. |
| Request authorization | Cho phép/từ chối theo resource và operation | Identity hợp lệ nhưng sai quyền. |
| Latency/connection | TLS handshake time, connection reuse, p95/p99 | Tốn handshake/không pool kết nối. |

**Không ghi toàn bộ chứng thư, private key, bearer token hoặc dữ liệu cá nhân tùy tiện.** Có thể ghi một fingerprint/serial cần thiết, đã được giới hạn theo chính sách cùng verified workload identity và trace ID để hỗ trợ điều tra.

Khi client nhận `502` từ gateway, cần nối trace/log giữa gateway và Inventory để phân biệt backend lỗi hay gateway không xác minh được chứng thư upstream. Tùy triển khai, request có thể không bao giờ tới Inventory app.

## 21. Các lỗi thiết kế và cấu hình thường gặp

| Anti-pattern | Rủi ro | Hướng cải thiện |
|---|---|---|
| Chấp nhận mọi cert do CA nội bộ cấp | Bất kỳ workload được CA cấp có thể vào API | Kiểm tra workload SAN/identity và authorization theo operation. |
| Tắt xác minh cert để “sửa lỗi” | Có thể kết nối nhầm server giả | Sửa chain/SAN/trust bundle đúng, không hạ bảo mật. |
| Dùng một cert/key tĩnh cho nhiều service | Lộ khóa ở một nơi ảnh hưởng hàng loạt | Cấp danh tính/cert riêng theo workload, rotation tự động. |
| Dùng CN hoặc filename cert làm identity | Có thể nhầm danh tính và bỏ qua SAN/profile | Xác minh đúng identity theo policy. |
| Cho test/dev CA được tin ở production | Mở rộng ranh giới tin cậy ngoài ý định | Tách trust domain/bundle và policy. |
| Bật mTLS ở gateway rồi để upstream plaintext không kiểm soát | Gây hiểu sai phạm vi bảo vệ | Thiết kế và kiểm thử từng hop, có policy chuyển tiếp danh tính. |
| Tin `X-Forwarded-Client-Cert` do client gửi | Caller giả mạo workload | Strip/overwrite ở proxy tin cậy và bảo vệ metadata. |
| Xem mTLS thành công là quyền admin | Xác thực bị nhầm thành phân quyền | Áp quyền tối thiểu, resource/method/tenant. |
| Hard-code private key trong image/repo | Lộ bí mật kéo dài | Key store/secret manager, cấp phát ngắn hạn, giới hạn đọc. |
| Không giám sát hạn chứng thư | Hết hạn đồng loạt gây outage | Alert, auto-renew, kiểm tra clock và trust bundle. |
| Retry nóng khi cert bị từ chối | Bão kết nối, khó chẩn đoán | Phân loại lỗi và cảnh báo, backoff/circuit breaker. |
| Mặc định mọi lỗi mTLS là `401` | Contract/client xử lý sai loại lỗi | Phân biệt TLS handshake, gateway và application authorization. |
| Mesh permissive hoặc bypass không kiểm thử | Có thể tồn tại đường vào không yêu cầu mTLS | Kiểm thử toàn bộ ingress/egress, port ngoại lệ và direct access. |
| Token user bị chuyển tiếp chỉ vì mTLS thành công | Lẫn quyền workload và end-user | Validate issuer/audience/scope/tenant; ủy quyền người dùng riêng. |

## 22. Kiểm thử hợp đồng mTLS ở mức tích hợp

Một bài test đạt không chỉ có “request trả 200 khi bật TLS”. Cần chứng minh **đúng peer, đúng CA, đúng identity, đúng quyền, đúng ranh giới và đúng phản hồi khi hỏng**.

| Kịch bản | Kỳ vọng |
|---|---|
| Orders có cert hợp lệ, đúng workload identity | TLS thành công, request được xét tiếp theo authorization. |
| Client không gửi cert khi mTLS bắt buộc | TLS bị từ chối hoặc request không đến application theo policy; không mặc định có `401`. |
| Client có cert do CA không được tin cấp | Từ chối ở tầng TLS. |
| Cert client đúng CA nhưng SAN thuộc workload khác | Không được truy cập dưới quyền Orders. |
| Cert đã hết hạn hoặc chưa có hiệu lực | Từ chối theo kiểm tra validity; ghi metric/cảnh báo. |
| Cert client không có usage/profile phù hợp | Từ chối theo policy. |
| Client kết nối sai server hostname/SAN | Client từ chối kết nối, không tắt verify để tiếp tục. |
| Orders cert đúng nhưng gọi operation ngoài quyền | Có thể có `403` sau handshake, không thực hiện thao tác. |
| Orders cert đúng nhưng yêu cầu kho ngoài tenant được cấp | Chặn theo object/tenant authorization. |
| Headers danh tính tự khai qua ingress | Bị strip hoặc bỏ qua, không giả mạo Orders. |
| Proxy terminate TLS rồi mở upstream mới | Peer identity và policy rõ theo từng hop; không tuyên bố sai là end-to-end. |
| Mesh chỉ bật permissive với một route | Kiểm thử phát hiện đường gọi không yêu cầu mTLS theo chính sách. |
| Cert leaf được gia hạn trước hết hạn | Kết nối mới dùng cert mới; không gây gián đoạn. |
| Rotation root/intermediate CA | Trong giai đoạn overlap, chain được xác minh; không mất trust bất ngờ. |
| Key/cert bị thu hồi hoặc identity bị gỡ quyền | Không tiếp tục truy cập sau khi cơ chế bảo vệ có hiệu lực. |
| Clock của một node sai lệch | Phát hiện lỗi thời hạn, không bỏ qua kiểm tra. |
| Gateway trả 503 khi upstream handshake lỗi | Log/metric xác định tầng lỗi, client không nhầm business failure. |
| Tải cao nhiều HTTP requests qua kết nối lâu dài | Độ trễ và handshake rate ở mức chấp nhận được. |
| Dev workload gọi production Inventory | Bị chặn bởi trust/policy của môi trường. |
| Thử công khai endpoint health/admin ngoài mesh | Không có đường bypass trái phép. |

### 22.1. Thử bằng curl ở môi trường kiểm thử

Khi có **chứng thư thử** và trust bundle hợp lệ, có thể gọi một endpoint được thiết kế cho mTLS:

```bash
curl -v --max-time 10 \
  --cacert ./test-ca.pem \
  --cert ./test-orders-client.crt \
  --key ./test-orders-client.key \
  'https://inventory.svc.example.test/v1/stock/p_204'
```

Ở đây các đường dẫn chỉ minh họa file kiểm thử; không phải chứng thư được cung cấp thật. `--cacert` xác định CA tin cậy để client xác minh server; `--cert` và `--key` cung cấp chứng thư/khóa client theo cách curl hỗ trợ.

Lưu ý:

- Không bật `-k`/`--insecure` để làm cho bài test thành công; làm như vậy vô hiệu hóa kiểm tra server certificate.
- Dùng CA và certificate **test** thay vì private key production trong tài liệu hoặc terminal chia sẻ.
- `-v` có thể ghi metadata kết nối; lưu log theo chính sách, tránh rò thông tin nhạy cảm.
- Nếu chạy bên ngoài mạng nội bộ, hostname test có thể không phân giải hoặc bị firewall chặn; test phải được thực hiện từ đúng môi trường có quyền.
- Không coi `curl -v` một mình là bằng chứng app thực thi đúng tất cả chính sách identity/authorization.

### 22.2. Thử không có chứng thư client

```bash
curl -v --max-time 10 \
  --cacert ./test-ca.pem \
  'https://inventory.svc.example.test/v1/stock/p_204'
```

Nếu endpoint yêu cầu mTLS bắt buộc tại đúng hop, kết nối không nên được phép đi vào đường xử lý ứng dụng dưới identity Orders. Kết quả có thể là lỗi TLS hoặc phản hồi gateway khác tùy topology. Phải quan sát **tại nơi terminate TLS** chứ không suy ra tất cả từ status hiển thị ở client.

## 23. Bài tập tình huống: bảo vệ đường gọi Orders → Inventory

Một doanh nghiệp có mô hình:

```text
Mobile App --HTTPS/token--> Public API Gateway
Public API Gateway --mTLS--> Orders Service
Orders Service --mTLS--> Inventory Service
Inventory Service --> Database
```

Nhóm hạ tầng phát hành certificate cho workload thông qua CA production. Orders trình bày SAN identity:

```text
spiffe://prod.example.test/ns/orders/sa/orders-api
```

Inventory đang cấu hình “chấp nhận mọi client cert do CA production cấp”, không kiểm tra identity cụ thể. Bên cạnh đó, một proxy của ứng dụng chuyển `X-Forwarded-Client-Cert` nhưng chưa loại bỏ giá trị do caller tự cung cấp. Một số replica Orders có cert sẽ hết hạn trong hai ngày. Một developer muốn thêm tùy chọn `skipVerify=true` “để tránh lỗi khi đổi CA”.

**Câu hỏi:**

1. mTLS đang chứng minh danh tính ở những hop nào? Mobile App có tự động được mTLS bảo vệ không?
2. Vì sao chấp nhận mọi cert cùng CA **chưa đủ** để Inventory biết caller là Orders?
3. Inventory cần kiểm tra những yếu tố nào của client certificate và policy?
4. Vì sao `X-Forwarded-Client-Cert` do caller tự đặt có thể nguy hiểm? Proxy cần làm gì?
5. Nếu đơn do người dùng A tạo, mTLS giữa Orders và Inventory có bảo đảm A được xem tồn kho của tenant B không? Cần những kiểm tra nào?
6. Nếu một cert Orders hết hạn và bị từ chối trước HTTP, client có nhận `401` không?
7. Đề xuất quy trình tự động gia hạn mà không gián đoạn khi CA và leaf certificate được thay lần lượt.
8. Nếu không thể xác minh certificate upstream, gateway có thể báo gì cho client? Phân biệt với lỗi nghiệp vụ.
9. Có nên bật `skipVerify` để giữ availability không? Những lựa chọn xử lý nào an toàn hơn?
10. Đề xuất ít nhất sáu contract tests, gồm trust, SAN, authZ, proxy header, rotation và tenant.

### Gợi ý giải quyết

- **(1)** Mobile dùng TLS xác thực server và token/session theo hợp đồng; **không mặc định** có client certificate. Các hop sau có thể dùng mTLS nếu triển khai đúng ở hai đầu mỗi hop.
- **(2)** CA tin cậy có thể cấp certificate cho nhiều service. Phải kiểm tra **identity của client** và chính sách cho phép Orders, không chỉ chain.
- **(3)** Xác minh trust path, validity, usage/EKU, bằng chứng sở hữu key, SAN workload identity và authorization theo endpoint/tenant; không coi CN là cơ chế thay thế phổ quát.
- **(4)** Nếu proxy không strip header, caller có thể tự khai là Orders. Chỉ proxy tin cậy được xác lập identity, truyền qua kênh/metadata được bảo vệ.
- **(5)** Không. mTLS chứng minh service gọi API, không chứng minh quyền của từng người dùng; Inventory phải áp dụng policy user/tenant hoặc bối cảnh ủy quyền được xác minh theo thiết kế.
- **(6)** Handshake có thể thất bại trước HTTP; thường không có `401`, mà là TLS/connection error. `401` chỉ có ý nghĩa khi request đã tới tầng HTTP áp dụng authentication scheme.
- **(7)** Theo dõi expiry, cấp cert mới trước hạn, chồng lấn trust bundle, reload an toàn và kiểm thử kết nối mới; có rollback phù hợp mà không tin lại cert đã bị lộ.
- **(8)** Gateway có thể trả `502`/`503` hoặc lỗi khác theo policy, nhưng Orders/Inventory app có thể chưa nhận request. Cần observability từng hop.
- **(9)** Không nên vô hiệu hóa verify. Sửa SAN/hostname, trust bundle, cấu hình CA và thứ tự rollout; đo lỗi trước khi cắt trust cũ.
- **(10)** Test cert hợp lệ, không có cert, cert sai CA, đúng CA sai SAN, thiếu quyền resource, tenant khác, header giả, cert hết hạn, CA rotation và route bypass.

**Bài tập mở rộng:** Vẽ sơ đồ xác thực cho ba hop và bổ sung bảng gồm `TLS peer identity – trust anchor – authorization source – đường đi khi certificate hết hạn – phương pháp quan sát`. Sau đó giả lập lỗi certificate rotation tại một replica và nêu cách khoanh vùng mà không tắt xác minh TLS.

## 24. Checklist trước khi triển khai mTLS giữa các service

- [ ] Xác định **đúng các hop** phải bắt buộc mTLS; không gộp nhầm các đoạn terminate TLS.
- [ ] Đã chọn workload identity rõ ràng, ổn định trong phạm vi phù hợp.
- [ ] Trust anchor và trust bundle được phân phối từ nguồn tin cậy, tách môi trường/tenant khi cần.
- [ ] Client kiểm tra server certificate **và server identity/SAN**, không bỏ verify.
- [ ] Server kiểm tra client certificate **và client identity/SAN**, không chỉ CA.
- [ ] Certificate validity, usage/EKU, thuật toán và chính sách thu hồi được cấu hình đúng.
- [ ] Có authorization riêng theo method/resource/tenant/user context khi cần.
- [ ] Có chính sách bảo vệ private key, không lưu vào image, source hoặc log.
- [ ] Có cơ chế bootstrap identity ngăn workload tự xin certificate mang tên khác.
- [ ] Rotation leaf, intermediate/root, trust bundle overlap và expiry alert được kiểm thử.
- [ ] Reverse proxy/mesh xử lý header danh tính, direct traffic và bypass đúng policy.
- [ ] Những endpoint health/admin/metrics có ranh giới bảo vệ rõ.
- [ ] Error handling phân biệt TLS handshake, upstream gateway và HTTP application error.
- [ ] Connection pooling, TLS overhead, rate limit và retry/backoff được đo theo tải.
- [ ] Audit và tracing ghi verified identity vừa đủ, không lộ private key/token.
- [ ] Contract test bao phủ cert hợp lệ/sai CA/sai SAN/hết hạn/rotation và cross-tenant access.
- [ ] Đã lên phương án incident response khi khóa bị lộ, identity mất quyền hoặc CA lỗi.

## 25. Ghi nhớ

**mTLS là TLS với xác thực hai phía:** client xác minh server; server cũng xác minh chứng thư client và bằng chứng sở hữu khóa riêng. Khi được cấu hình đúng, mTLS giúp bảo vệ kênh và xác thực **workload/service identity** giữa các hệ thống. Tuy nhiên, **certificate hợp lệ chưa đồng nghĩa request được phân quyền**; server vẫn phải kiểm tra thao tác, tài nguyên, tenant và khi cần cả danh tính người dùng cuối.

Thiết kế mTLS tốt đòi hỏi hơn việc “bật một cờ TLS”: cần CA/trust bundle đúng, SAN và chính sách identity rõ, quản lý private key, cấp/gia hạn chứng thư tự động, kiểm soát proxy/mesh, hiểu các ranh giới terminate TLS và phân loại lỗi handshake khác HTTP. Các cam kết này phải được phản ánh trong **hợp đồng tích hợp, tài liệu vận hành và kiểm thử end-to-end**, bởi một thay đổi chứng thư hoặc cấu hình gateway cũng có thể khiến request–response giữa các dịch vụ thất bại dù business API không hề thay đổi.

**Tài liệu tham khảo:** [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446) (TLS handshake và certificate authentication); [RFC 5280 — Internet X.509 Public Key Infrastructure Certificate and CRL Profile](https://www.rfc-editor.org/rfc/rfc5280) (certificate chain, usage, validity); [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525) (xác minh danh tính dịch vụ); [RFC 9325 — Recommendations for Secure Use of TLS and DTLS](https://www.rfc-editor.org/rfc/rfc9325) (cấu hình an toàn); [SPIFFE](https://spiffe.io/) (workload identity và trust domain); [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (status, HTTP authorization); [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) (biểu diễn lỗi ứng dụng).
