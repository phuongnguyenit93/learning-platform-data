# Cấp phát, lưu giữ, luân chuyển và thu hồi thông tin bí mật

## 1. Vì sao vòng đời secret là một phần của hợp đồng API?

Trong mô-đun **INTEGRATION_API_FUNDAMENTALS**, API là **hợp đồng giao tiếp giữa các hệ thống**: từ request–response, HTTP, dữ liệu và lỗi đến bảo mật, độ tin cậy, hiệu năng và khả năng tương thích. Khi hai dịch vụ kết nối với nhau, chúng thường cần một **danh tính** và một cách **chứng minh danh tính**. Thông tin dùng để chứng minh ấy có thể là API key, mật khẩu, OAuth client secret, access token, private key hoặc credential ngắn hạn của workload.

Ví dụ một hệ thống đặt hàng gọi dịch vụ thanh toán:

~~~mermaid
flowchart LR
    O["Order Service"] -->|"HTTPS + credential"| P["Payment API"]
    O --> S["Secret Manager"]
    I["Identity / Credential Issuer"] --> S
    I --> P
    P --> A["Authorization + Audit"]
~~~

Nếu credential bị lộ, kẻ khác có thể giả mạo Order Service. Nếu credential hết hạn mà không được thay kịp, thanh toán có thể ngừng hoạt động. Nếu thay khóa một phía nhưng phía kia chưa nhận, hệ thống có thể trả hàng loạt lỗi 401. Nếu thu hồi credential cũ quá sớm, những worker chạy lâu có thể tiếp tục dùng khóa đã mất hiệu lực.

Vì thế, bảo mật không chỉ là thêm header `Authorization`. Hợp đồng tích hợp cần mô tả **toàn bộ vòng đời thông tin bí mật**:

~~~text
Cấp phát -> Phân phối -> Lưu giữ/sử dụng -> Giám sát
                   |                |
                   v                v
               Luân chuyển -> Ngừng dùng khóa cũ
                                   |
                                   v
                             Thu hồi / hủy
~~~

Mỗi bước phải có người hoặc hệ thống chịu trách nhiệm, điều kiện kiểm soát, cách kiểm chứng và phương án phục hồi. Một secret chỉ an toàn nếu **được tạo đúng, đi đến đúng nơi, dùng trong đúng phạm vi và có thể ngừng hiệu lực khi cần**.

### Mục tiêu bài học

Sau bài này, người học có thể:

- Phân biệt **identity, credential, secret, token, certificate và key material**.
- Thiết kế quy trình **cấp phát** theo danh tính dịch vụ, quyền tối thiểu và thời hạn thích hợp.
- Chọn cách **lưu giữ, truy xuất và phân phối** mà không đưa secret vào source code hay logs.
- Thực hiện **rotation có giai đoạn chồng lấp** để hạn chế downtime.
- Hiểu **expiration, deactivation, revocation** và giới hạn thực tế của việc thu hồi token.
- Xây dựng **runbook ứng phó rò rỉ**, audit, metrics và bộ kiểm thử hợp đồng.

## 2. Phân biệt danh tính, thông tin bí mật và quyền truy cập

Những khái niệm này liên quan nhưng không thể dùng thay nhau.

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Identity / principal** | Chủ thể mà hệ thống nhận diện | Service account `orders-production` |
| **Credential** | Bằng chứng hoặc cơ chế để xác thực chủ thể | API key, client secret, private key, token |
| **Secret** | Thông tin phải giữ kín để tránh bị lạm dụng | Giá trị API key, private key, refresh token |
| **Public identifier** | Định danh có thể dùng để chọn tài khoản/khóa | Client ID, key ID, certificate serial |
| **Authentication** | Xác minh ai đang gọi | Kiểm tra token, chữ ký, mTLS |
| **Authorization** | Quyết định chủ thể được làm gì | Scope `payments:create` trên tenant A |
| **Credential issuer** | Thành phần tạo/cấp/điều phối credential | Identity Provider, API key service, PKI |
| **Resource server** | API nhận request và kiểm tra quyền | Payment API |

**Client ID không mặc nhiên là secret.** Trong OAuth, `client_id` thường được dùng để nhận diện ứng dụng, còn `client_secret` là thông tin xác thực của *confidential client*. Một chứng chỉ X.509 công khai không phải secret; **private key** tương ứng mới phải được bảo vệ.

### 2.1. Secret không đồng nghĩa với quyền

Một API key hợp lệ có thể chỉ cấp quyền **đọc trạng thái thanh toán**, không được tạo hoàn tiền. Việc xác thực thành công **không** có nghĩa request được phép thực hiện mọi thao tác.

~~~http
GET /v1/payments/PAY-42 HTTP/1.1
Host: payments.example.com
Authorization: Bearer <access-token-redacted>
~~~

Nếu token chỉ có scope đọc, gọi:

~~~http
POST /v1/refunds HTTP/1.1
Host: payments.example.com
Authorization: Bearer <access-token-redacted>
Content-Type: application/json

{"paymentId":"PAY-42","amountMinor":125000}
~~~

cần bị từ chối nếu quyền hoàn tiền không được cấp, dù token **hoàn toàn hợp lệ về mặt xác thực**.

### 2.2. Mỗi môi trường phải có danh tính riêng

Không nên dùng một credential chung cho:

- Production và staging.
- Dịch vụ đặt hàng và dịch vụ báo cáo.
- Nhiều tenant độc lập.
- Nhân viên quản trị và ứng dụng tự động.

Tách danh tính và phạm vi giúp **thu hồi một credential mà không làm tê liệt toàn bộ hệ thống**, đồng thời biết được credential nào đã thực hiện hành động nào.

## 3. Những loại secret thường gặp trong tích hợp API

| Loại | Đặc điểm | Lưu ý vòng đời |
| --- | --- | --- |
| **API key tĩnh** | Chuỗi ngẫu nhiên dùng trực tiếp với một API | Cần ID, scope, thời hạn, rotation và revoke |
| **OAuth client secret** | Credential của confidential client khi trao đổi với authorization server | Không đặt trong ứng dụng public; đổi credential theo cấu hình issuer |
| **Access token** | Bằng chứng truy cập một resource, thường ngắn hạn | Kiểm tra audience, scope, expiry; có thể là opaque hoặc JWT |
| **Refresh token** | Có thể dùng để lấy access token mới | Nhạy cảm, cần lưu giữ chặt, rotation/reuse detection nếu được hỗ trợ |
| **Private key** | Vật liệu ký/chứng minh sở hữu khóa | Tốt nhất nằm trong KMS/HSM hoặc vùng lưu bảo vệ; cần rotation và key ID |
| **mTLS client private key** | Chứng minh danh tính endpoint trong TLS hai chiều | Quản lý certificate, private key, expiry, trust và revoke |
| **Database password** | Credential dịch vụ dùng truy cập dữ liệu | Không hardcode; quyền DB tối thiểu; đổi an toàn |
| **Webhook signing secret** | Khóa để xác minh chữ ký webhook | Cần giai đoạn chấp nhận khóa cũ/mới và chống replay |

Không phải loại nào cũng nên xử lý bằng một cơ chế rotation duy nhất. Ví dụ:

- **API key** thường được kiểm tra bằng tra cứu record của key.
- **JWT** có thể được API xác thực chữ ký cục bộ và chưa cần gọi issuer cho mỗi request.
- **mTLS** liên quan tới chứng chỉ, CA chain, trust policy và private key.
- **Refresh token** thường có cơ chế rotation và phát hiện sử dụng lại riêng của authorization server.

### 3.1. Ưu tiên credential ngắn hạn khi phù hợp

Khi hạ tầng cho phép, service-to-service nên cân nhắc **workload identity** hoặc credential tạm thời được phát theo danh tính workload, thay vì một API key dài hạn chia sẻ giữa nhiều container.

Lợi ích:

- Giảm thời gian credential bị đánh cắp còn sử dụng được.
- Ít cần phát tán một chuỗi bí mật dài hạn.
- Có thể gắn quyền vào identity và chính sách ở issuer.
- Thuận lợi cho audit và rotation tự động.

Nhưng credential ngắn hạn **vẫn phải được bảo vệ**, và hệ thống phải xử lý sự cố issuer, đồng hồ, cache, refresh và khả năng phục hồi. Không nên xem thời gian sống ngắn là lý do bỏ qua phân quyền hoặc kiểm soát log.

## 4. Cấp phát secret: tạo đúng chủ thể, đúng phạm vi, đúng thời hạn

### 4.1. Quy trình cấp phát nên bắt đầu từ câu hỏi nghiệp vụ

Trước khi phát hành credential cho Order Service gọi Payment API:

1. **Ai dùng?** `orders-production`, không phải “admin chung”.
2. **Dùng ở đâu?** Production, một hệ thống hoặc một tenant được xác định.
3. **Dùng để làm gì?** Tạo payment intent, đọc payment status; không tự động có quyền refund.
4. **Dùng trong bao lâu?** Chọn TTL phù hợp với loại credential và khả năng tự động đổi.
5. **Ai phê duyệt?** Chủ sở hữu hệ thống hoặc chính sách cấp phát tự động được ủy quyền.
6. **Ai có thể xem/thay/thu hồi?** Tài khoản vận hành và service account được phép.
7. **Khi bị lộ sẽ ảnh hưởng gì?** Blast radius theo scope, tenant và rate limit.
8. **Đổi bằng cách nào?** Issuer và consumer có hỗ trợ hai credential cùng hiệu lực không?

Những thông tin này nên trở thành **metadata của credential**, không nằm trong một tệp ghi chú thủ công rời rạc.

### 4.2. Metadata nên được lưu

~~~json
{
  "credentialId": "cred-orders-prod-02",
  "ownerService": "orders-production",
  "environment": "production",
  "tenantId": "TENANT-81",
  "allowedScopes": [
    "payments:create",
    "payments:read"
  ],
  "issuedAt": "2026-11-27T08:00:00Z",
  "expiresAt": "2027-02-27T08:00:00Z",
  "status": "active"
}
~~~

Đây là **metadata minh họa** có thể được trả cho quản trị viên được ủy quyền, **không chứa giá trị secret**. Nếu hệ thống quản lý credential có thể xem secret lại bất kỳ lúc nào, rủi ro lộ qua UI, log hoặc tài khoản vận hành sẽ tăng. Với API key tĩnh, thường nên **chỉ hiển thị giá trị đầy đủ một lần khi tạo**, sau đó không thể truy xuất lại.

### 4.3. Tạo giá trị bằng nguồn ngẫu nhiên mật mã

API key do server phát phải có **entropy đủ cao** và được tạo bằng **cryptographically secure random number generator (CSPRNG)**. Không dùng:

- Timestamp cộng số tăng dần.
- UUID tự chế với random không đảm bảo mật mã.
- Tên user + ngày tạo + chuỗi cố định.
- Giá trị lấy từ PRNG dùng cho mô phỏng/test không an toàn.
- Chuỗi ngắn dễ brute force.

Ví dụ mô tả cấu trúc:

~~~text
API key (mô hình khái niệm):
  prefix:    để nhận diện loại key, không phải bí mật
  keyId:     định danh record key, không phải bí mật
  secret:    phần ngẫu nhiên dài, chỉ hiển thị một lần

Chỉ secret ngẫu nhiên có entropy cao mới là bằng chứng sở hữu.
~~~

Độ dài ký tự hiển thị không đồng nhất với entropy: mã hóa Base64/hex chỉ **biểu diễn** các byte ngẫu nhiên, không tự làm nguồn ngẫu nhiên mạnh hơn.

### 4.4. Cấp quyền tối thiểu ngay từ đầu

Không nên phát một khóa có quyền `*:*` cho thao tác chỉ cần tạo đơn. Quyền tối thiểu gồm:

- **Scope hành động**: `payments:create` khác `refunds:create`.
- **Giới hạn tài nguyên/tenant**: chỉ được tác động tới dữ liệu thuộc phạm vi đã cấp.
- **Môi trường**: khóa staging không dùng được ở production.
- **Thời hạn**: không tồn tại vô hạn nếu nghiệp vụ không cần.
- **Điều kiện bổ sung** nếu phù hợp: mTLS binding, nguồn gọi tin cậy, rate limit hoặc chính sách thiết bị.

Giới hạn theo IP có thể là một **lớp phòng vệ bổ sung**, nhưng không thay thế xác thực và có thể gây vấn đề với NAT, proxy hoặc thay đổi địa chỉ của workload.

### 4.5. Không phát “một khóa cho cả công ty”

Một credential chia sẻ khiến:

- Không xác định được service nào gây lỗi hoặc có dấu hiệu bị chiếm.
- Không thể thu hồi chỉ một consumer.
- Rotation đòi đồng bộ tất cả dịch vụ.
- Scope phải mở rộng theo nhu cầu lớn nhất, làm tăng blast radius.

Tốt hơn là **identity riêng cho mỗi workload/tích hợp**, với inventory có thể truy vết owner và mục đích.

## 5. Phân phối secret: làm sao credential đến đúng workload?

Cấp phát không kết thúc khi issuer tạo xong key. Credential phải được đưa tới consumer bằng **kênh có xác thực và mã hóa**, không rơi vào nơi lưu trữ ngoài ý muốn.

~~~mermaid
sequenceDiagram
    participant I as Identity / Issuer
    participant M as Secret Manager
    participant W as Order Workload
    participant A as Payment API
    I->>I: Tạo credential + scope + expiry
    I->>M: Lưu secret an toàn theo phiên bản
    W->>M: Xác thực workload identity
    M-->>W: Trả secret theo quyền truy xuất
    W->>A: HTTPS + credential
    A->>A: Kiểm tra credential và authorization
    A-->>W: Response theo hợp đồng
~~~

### 5.1. Những kênh cần tránh

- Gửi secret qua email, tin nhắn hoặc ticket không có cơ chế kiểm soát thích hợp.
- Dán secret vào pull request hoặc bình luận code review.
- Truyền secret trong query string như `?api_key=...` vì URL dễ xuất hiện trong logs, lịch sử, analytics và referrer.
- Đưa secret vào đường dẫn URL, tên file, tên image hoặc metadata dễ lộ.
- Truyền secret từ CI vào log của bước build.

### 5.2. Kênh được ưu tiên

- Secret manager có **authentication bằng danh tính workload** và policy truy cập cụ thể.
- Credential tạm thời do identity provider phát trực tiếp cho workload đã xác thực.
- Hệ thống phân phối certificate/private key được quản lý, có cơ chế refresh an toàn.
- Cơ chế inject secret vào container/runtime **không ghi vào image hoặc source control**.

Ngay cả khi dùng secret manager, **lớp cuối cùng đưa giá trị vào tiến trình** vẫn cần kiểm soát: environment variables, file mount, process arguments và heap memory đều có các rủi ro riêng.

## 6. Lưu giữ secret: không hardcode và không coi mã hóa là đủ

### 6.1. Secret manager và KMS giải quyết những bài toán khác nhau

| Thành phần | Vai trò chính |
| --- | --- |
| **Secret manager** | Lưu phiên bản secret, kiểm soát truy cập, audit, cấp phát và rotation workflow |
| **KMS** | Quản lý key dùng cho mã hóa/giải mã hoặc ký, thực thi policy về việc sử dụng key |
| **HSM** | Bảo vệ vật liệu khóa và thực hiện thao tác mật mã trong phần cứng chuyên dụng |
| **Workload identity provider** | Cấp danh tính hoặc token ngắn hạn cho workload đã được xác minh |
| **Certificate authority / PKI** | Phát hành và quản lý chứng chỉ, chuỗi tin cậy và đôi khi cơ chế thu hồi |

Một secret manager có thể sử dụng KMS để mã hóa dữ liệu lưu trữ; nhưng **mã hóa at rest không thay thế authorization, audit, isolation và rotation**.

### 6.2. Không đặt secret trong source code hoặc image

Sai:

~~~text
config:
  payment_api_key: "REAL_SECRET_VALUE_HERE"
~~~

Đây là **chuỗi ký hiệu để minh họa lỗi thiết kế**, không phải credential thật.

Cách tốt hơn là mã ứng dụng chỉ biết **tham chiếu định danh** đến secret:

~~~yaml
paymentApi:
  endpoint: "https://payments.example.com"
  credentialRef: "secret://production/orders/payment-api"
~~~

`secret://...` là **quy ước giả định của bài học**, không phải URI scheme tiêu chuẩn. Runtime có quyền truy cập secret manager thông qua identity riêng; file config không chứa secret.

### 6.3. Environment variable không tự động trở thành “an toàn”

Đưa secret vào biến môi trường tốt hơn hardcode trong repository ở nhiều tình huống, nhưng **không phải nơi lưu trữ bí mật lý tưởng trong mọi hệ thống**:

- Có thể bị lộ qua debug dump, công cụ quản trị tiến trình, cấu hình deployment hoặc log in env.
- Có thể tồn tại ở nhiều process con.
- Một số runtime chỉ đọc giá trị lúc khởi động, khiến rotation cần restart.
- Khi lộ deployment manifest hoặc hệ thống CI, secret vẫn có nguy cơ bị truy cập.

Nếu phải dùng environment variables, cần hạn chế quyền đọc, không in env, không truyền qua command line và có quy trình cập nhật/khởi động lại có kiểm soát. Nếu runtime hỗ trợ, có thể dùng **file mount với quyền hạn chặt** hoặc SDK lấy secret bằng identity, kèm refresh an toàn.

### 6.4. Bộ nhớ tiến trình và log

Secret cuối cùng thường phải được sử dụng trong bộ nhớ để ký hoặc gửi request, trừ khi thao tác khóa nằm hoàn toàn trong KMS/HSM. Do đó:

- Không log request headers có chứa credential.
- Không log toàn bộ configuration object hoặc exception kèm token.
- Che/mask dữ liệu trong tracing, APM, debug và hệ thống hỗ trợ khách hàng.
- Giới hạn quyền truy cập memory dump và thời gian lưu log.
- Giảm thời gian giữ secret trong bộ nhớ nếu kiến trúc cho phép.
- Không coi **xóa biến trong code** là bảo đảm các byte đã biến mất hoàn toàn khỏi bộ nhớ do runtime, garbage collector hoặc crash dump.

**Redaction là yêu cầu xuyên suốt các tầng**, gồm gateway, reverse proxy, service, monitoring và support tooling.

## 7. Không lưu API key thô nếu server chỉ cần kiểm tra tính hợp lệ

Với API key tĩnh có entropy cao và được issuer tạo ngẫu nhiên, resource server có thể **lưu giá trị dẫn xuất một chiều** để so sánh/tra cứu, thay vì lưu plaintext key.

Ví dụ mô hình:

~~~text
Khi cấp key:
  fullKey = prefix + keyId + highEntropySecret
  record = {
      keyId,
      secretVerifier = HMAC(serverLookupKey, highEntropySecret),
      scopes,
      owner,
      expiresAt,
      status
  }
  trả fullKey đúng một lần cho caller được phép

Khi xác thực:
  tìm record theo keyId
  kiểm tra status / expiry / scope
  tính verifier từ secret được gửi
  so sánh an toàn với verifier đã lưu
~~~

Đây là **pseudocode kiến trúc**; cách tạo, lưu key HMAC, định dạng key và xử lý thời gian so sánh phải do hệ thống bảo mật cụ thể triển khai đúng.

Phân biệt:

- **API key ngẫu nhiên entropy cao:** có thể lưu digest/HMAC để xác minh mà không giữ key thô.
- **Mật khẩu do người dùng chọn:** thường có entropy thấp hơn và dễ đoán; cần **password hashing chuyên dụng có salt và cost** như Argon2id theo chính sách, không chỉ dùng SHA-256 không salt.
- **Private key** dùng để ký/giải mã: hệ thống phải có khả năng **sử dụng key material hoặc gọi KMS/HSM**, nên không thể thay bằng hash để thực hiện ký.

Không áp dụng một mô hình lưu trữ cho mọi loại secret.

## 8. Sử dụng secret trong HTTP request mà không làm lộ qua kênh phụ

### 8.1. Bearer access token

~~~http
POST /v1/payments HTTP/1.1
Host: payments.example.com
Authorization: Bearer <access-token-redacted>
Content-Type: application/json
Idempotency-Key: payment-ORD-81-01

{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}
~~~

Trong ví dụ, dấu `<access-token-redacted>` là **placeholder**, không phải token có thể sử dụng. Khi sử dụng bearer token, **bất kỳ bên nào chiếm được token hợp lệ có thể thử dùng token** trong giới hạn quyền và thời gian sống, trừ khi có thêm cơ chế ràng buộc token với người sở hữu khóa/kênh.

Vì vậy:

- Chỉ gửi qua **HTTPS/TLS được xác thực**.
- Không đưa token vào query string, log hoặc thông báo lỗi.
- Kiểm tra `audience`, issuer, scope, expiry và quyền trên resource.
- Không gửi lại bearer token sang origin khác khi gặp redirect nếu không có chính sách tin cậy rõ ràng.

### 8.2. API key trong header riêng

Một API có thể công bố:

~~~http
GET /v1/inventory/BOOK-42 HTTP/1.1
Host: inventory.example.com
X-API-Key: <api-key-redacted>
~~~

`X-API-Key` chỉ là ví dụ về **header do API tự định nghĩa**, không phải một chuẩn xác thực chung bắt buộc. Gateway và ứng dụng phải thống nhất nơi đọc credential, cách che log, phạm vi quyền và lỗi xác thực.

### 8.3. mTLS

Với mutual TLS, client có thể chứng minh danh tính qua certificate/private key trong TLS handshake. Server cần kiểm tra **chuỗi tin cậy và danh tính được ủy quyền**, không chỉ việc “có chứng chỉ”:

~~~text
Client workload
   |
   | TLS handshake + client certificate
   v
API ingress
   |
   +-- verify CA/trust policy
   +-- verify certificate validity and identity
   +-- map identity to authorized scopes/resources
   v
Resource API
~~~

Nếu TLS kết thúc ở gateway, đường đi tiếp tới backend cần **ranh giới tin cậy và truyền danh tính** an toàn. Không tự tin một header định danh client do caller bên ngoài có thể tùy ý đặt.

## 9. Đặt thời hạn sống và refresh: credential không nên tồn tại vô hạn

Một vòng đời có thể có các mốc:

~~~text
issuedAt ---- active ---- rotateBy ---- expiresAt
                  |
                  +---- revokedAt (có thể xảy ra trước expiry)
~~~

### 9.1. Expiration khác rotation

- **Expiration:** credential bị từ chối khi vượt thời hạn hiệu lực đã công bố.
- **Rotation:** thay credential đang dùng bằng credential mới, thường có quy trình chuyển đổi.
- **Revocation:** chủ động vô hiệu hóa credential trước thời hạn hoặc khi không còn được phép dùng.

Một credential có thể **chưa hết hạn nhưng đã bị thu hồi**. Một credential có thể đã được rotation nhưng **vẫn còn hiệu lực trong giai đoạn chồng lấp**.

### 9.2. TTL là quyết định về rủi ro và khả năng vận hành

TTL ngắn:

- Giảm thời gian credential bị lộ còn dùng được.
- Tăng nhu cầu refresh và độ phụ thuộc vào issuer/secret service.
- Có thể gây outage nếu client không tự lấy credential mới đúng cách.

TTL dài:

- Dễ vận hành hơn nếu hạ tầng còn thủ công.
- Tăng cửa sổ lạm dụng khi bị rò rỉ.
- Yêu cầu kiểm soát rotation, inventory và thu hồi cẩn thận hơn.

**Không tồn tại một TTL chung phù hợp cho mọi secret.** Hãy phân loại theo khả năng tự động cấp phát, độ nhạy quyền, rủi ro rò rỉ và đặc tính kết nối.

### 9.3. Kiểm tra thời gian và lệch đồng hồ

Token có trường thời gian như `exp` và `nbf` có thể bị ảnh hưởng bởi lệch đồng hồ. Resource server phải cấu hình đồng bộ thời gian và một khoảng leeway nhỏ nếu chính sách hỗ trợ; không mở leeway quá lớn làm suy giảm ý nghĩa expiry.

Client nên chủ động refresh **trước khi token hết hạn**, có jitter để tránh hàng nghìn workload đồng loạt gọi issuer, và giới hạn số lần retry khi issuer quá tải.

## 10. Luân chuyển secret: một thay đổi phối hợp giữa issuer và consumer

**Rotation** là quy trình thay một credential bằng credential khác mà không cần giữ mã bí mật cũ vô thời hạn.

Ví dụ Order Service dùng API key `K-old` để gọi Payment API; cần thay sang `K-new`.

### 10.1. Rotation an toàn có giai đoạn chồng lấp

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant M as Secret Manager
    participant P as Payment API
    P->>P: Phát hành K-new, K-old vẫn hợp lệ
    P->>M: Cập nhật phiên bản secret mới
    M-->>O: Workload nhận K-new
    O->>P: Request dùng K-new
    P-->>O: 2xx và audit keyId mới
    Note over O,P: Xác minh mọi replica/worker đã chuyển
    P->>P: Vô hiệu hóa K-old
    O->>P: Chỉ dùng K-new
~~~

Các bước:

1. **Chuẩn bị:** biết owner, consumer, môi trường, scope, TTL và policy rollback.
2. **Tạo khóa mới:** phát hành `K-new` với scope tương đương hoặc scope được thu hẹp có chủ đích.
3. **Chồng lấp:** tạm thời chấp nhận cả `K-old` và `K-new` nếu mô hình credential cho phép.
4. **Phân phối:** cập nhật secret manager hoặc cơ chế workload identity.
5. **Chuyển consumer:** rolling restart/reload/refresh có kiểm soát; không cập nhật toàn bộ đồng thời nếu có rủi ro.
6. **Xác minh:** theo dõi request dùng `keyId` mới trên mọi instance, job, worker và đường xử lý hiếm.
7. **Thu hồi khóa cũ:** sau khi đạt điều kiện an toàn hoặc theo hạn chót bảo mật.
8. **Đối soát:** kiểm tra 401/403, lỗi downstream, audit và trạng thái các client.

**Điểm bắt buộc:** Thời gian chồng lấp **không nên kéo dài vô hạn** vì sẽ làm tăng số credential đang hoạt động. Cần lịch và điều kiện kết thúc rõ ràng.

### 10.2. Nếu provider chỉ cho một secret tại một thời điểm?

Một số hệ thống legacy không cho hai key cùng hiệu lực. Khi đó **không thể giả định zero-downtime rotation** chỉ nhờ đổi config.

Cần cân nhắc:

- Dùng danh tính/service account mới song song rồi chuyển traffic.
- Cơ chế proxy trung gian đã được bảo vệ.
- Cửa sổ bảo trì có thông báo, nếu thực sự không có cách chồng lấp.
- Cải tiến provider hoặc đổi loại authentication lâu dài.

Nếu không thể chuyển an toàn, phải **nói rõ downtime và phương án xử lý**, không ghi trong runbook rằng mọi rotation đều không gián đoạn.

### 10.3. Thế nào là “đã chuyển xong”?

Không chỉ kiểm tra rằng deployment mới đã thành công. Còn phải xét:

- Worker chạy lâu chưa restart.
- Tác vụ queue giữ credential cũ trong cấu hình.
- Cron job chỉ chạy một lần mỗi tuần.
- Client ở vùng khác hoặc disaster recovery site.
- Batch retry dùng snapshot cấu hình cũ.
- Kết nối đang giữ token/certificate cũ.
- Hệ thống backup/restore có thể khởi tạo lại credential cũ.

Một điều kiện đủ thực hành có thể là: **không còn request hợp lệ dùng key cũ trong khoảng quan sát lớn hơn chu kỳ gọi tối đa đã biết**, kèm inventory consumer xác nhận. Điều này vẫn cần đánh giá riêng với job hiếm và hệ thống offline.

## 11. Rotation của secret manager và ứng dụng sử dụng cache

Lưu secret phiên bản mới **không có nghĩa mọi process tự động cập nhật**. Trong runtime:

~~~text
Secret Manager:
  version 12 = K-old
  version 13 = K-new
  current -> version 13

Order Service instance A:
  cache -> K-new

Order Service instance B:
  cache -> K-old
~~~

Instance B vẫn dùng khóa cũ cho đến khi reload, TTL cache hết hoặc được restart.

### 11.1. Chiến lược refresh

| Cách làm | Ưu điểm | Rủi ro/điều kiện |
| --- | --- | --- |
| Fetch secret mỗi request | Ít giữ cache stale | Tăng latency và phụ thuộc secret manager |
| Cache theo TTL ngắn | Giảm call, có cơ chế tự cập nhật | Cần TTL hợp lý và xử lý refresh lỗi |
| Watch/push update | Đổi gần thời gian thực | Cần xử lý mất event, reconnect và race |
| Rolling restart | Đơn giản cho app load config lúc start | Cần capacity dự phòng, kiểm soát thứ tự rollout |
| Workload token ngắn hạn | Rotation thường xuyên và tự động | Phụ thuộc issuer, token refresh và clock |

Không chọn “fetch mỗi request” một cách máy móc: nếu secret manager tạm lỗi, API có thể bị ảnh hưởng toàn diện. Có thể cần cache an toàn, TTL hợp lý và cơ chế phục hồi; nhưng **không được cố sử dụng mã đã thu hồi** chỉ để tiếp tục phục vụ.

### 11.2. Tách quyền đọc và quyền quản lý secret

Workload chỉ cần **đọc secret cụ thể**. Nó thường **không cần quyền tạo/xóa/sửa chính sách** của mọi secret. Pipeline rotation cần quyền khác, có audit và kiểm soát riêng.

Nếu mọi process có quyền thay secret, một lỗi ứng dụng có thể làm hỏng credential của nhiều dịch vụ.

## 12. Rotation cặp khóa ký JWT và JWKS

Khi issuer ký JWT bằng private key, resource server thường xác minh bằng public key được công bố qua **JWKS** hoặc cơ chế phân phối khóa tương đương.

### 12.1. Hai loại khóa có vai trò khác nhau

- **Private signing key:** bí mật, chỉ issuer được phép dùng để ký; nên bảo vệ bằng KMS/HSM khi phù hợp.
- **Public verification key:** công khai có kiểm soát tính xác thực nguồn; resource server dùng để xác minh chữ ký.
- **`kid` (key ID):** giúp chọn khóa xác minh phù hợp; **không phải bí mật** và không tự chứng minh token đáng tin.

Ví dụ JWT header minh họa:

~~~json
{
  "alg":"RS256",
  "typ":"JWT",
  "kid":"signing-2026-b"
}
~~~

Client/validator không được tin thuật toán hoặc URL lấy khóa do header token tùy ý đưa ra. Validator phải có **allowlist thuật toán và issuer/trust source cố định**, tránh các sai cấu hình liên quan đến algorithm confusion hoặc key substitution.

### 12.2. Trình tự rotation tránh gãy xác minh token

1. Sinh key pair mới `B` và bảo vệ private key.
2. **Công bố public key B** trong JWKS/trust source trong khi vẫn giữ public key A.
3. Đợi validator lấy được khóa B, tính đến cache TTL và propagation.
4. Chuyển issuer sang **ký token mới bằng private key B**.
5. Tiếp tục công bố public key A đủ lâu để các **token hợp lệ đã ký bằng A** còn xác minh được.
6. Khi các token A hết hiệu lực và cache đã được xử lý theo chính sách, gỡ A.
7. Thu hồi/hủy private key A theo retention và incident policy.

~~~text
Thời đoạn 1:  Issuer ký A     JWKS công bố [A]
Thời đoạn 2:  Issuer ký A     JWKS công bố [A, B]
Thời đoạn 3:  Issuer ký B     JWKS công bố [A, B]
Thời đoạn 4:  Issuer ký B     JWKS công bố [B]
~~~

**Không gỡ public key A ngay khi issuer bắt đầu ký B** nếu vẫn tồn tại access token A chưa hết hạn mà hệ thống có trách nhiệm chấp nhận.

### 12.3. Rotation key khác với thu hồi từng JWT

JWT được resource server xác minh **ngoại tuyến** có thể tiếp tục được chấp nhận cho tới `exp` nếu:

- Chữ ký vẫn hợp lệ dưới public key còn tin cậy.
- Resource server không tra cứu trạng thái thu hồi.
- Chưa có chính sách đặc biệt buộc từ chối token.

Thu hồi **một refresh token** hoặc client secret không tự động làm mọi access token đã phát hành mất hiệu lực ở resource server. Muốn revocation gần tức thời cần thiết kế bổ sung, ví dụ:

- Access token rất ngắn hạn và không refresh sau revoke.
- Introspection/reference token với kiểm tra trạng thái.
- Denylist theo token ID hoặc session/credential version có TTL.
- Key revoke với phạm vi rộng, chấp nhận ảnh hưởng tới mọi token ký bằng key đó.

Mỗi cách có độ trễ, chi phí và blast radius khác nhau.

## 13. Refresh token rotation và phát hiện dùng lại

Trong OAuth, refresh token thường có quyền đổi lấy access token mới. Vì vậy nó nhạy cảm và có thể tồn tại lâu hơn access token.

Một cơ chế **refresh token rotation** điển hình:

~~~text
Client có RT-1
  -> gửi RT-1 đến authorization server
  <- nhận access token mới + RT-2

RT-1 không còn hợp lệ theo cơ chế rotation.

Nếu RT-1 bị sử dụng lại:
  -> authorization server có thể phát hiện replay
  -> kích hoạt chính sách từ chối/thu hồi token family/session
~~~

Những điều cần lưu ý:

- Chính sách **reuse detection** và cách xử lý token family là **đặc tính của issuer**, không mặc định giống nhau.
- Client phải **lưu RT-2 an toàn** trước khi bỏ RT-1, với ranh giới cập nhật phù hợp.
- Hai request refresh đồng thời có thể gây race hoặc bị hiểu là reuse; client nên phối hợp refresh cho một session.
- Mất response sau khi issuer đã rotate có thể khiến client giữ RT-1 không còn hợp lệ; cần có luồng **reauthentication** hoặc phục hồi do provider hỗ trợ.
- Không log hoặc gửi refresh token vào API tài nguyên; nó thường chỉ dành cho authorization server.

Với **OAuth client credentials** dùng cho machine-to-machine, access token thường được lấy trực tiếp bằng cách xác thực client; flow này **thường không phát refresh token**. Không cần tự tạo cơ chế refresh token nếu giao thức/issuer không có.

## 14. Thu hồi secret: ngừng hiệu lực không giống xóa một bản ghi

**Revocation** là thao tác chủ động chấm dứt việc chấp nhận credential theo chính sách, có thể trước `expiresAt`.

Ví dụ:

~~~http
POST /v1/credentials/cred-orders-prod-02/revocations HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/json

{
  "reason":"suspected_compromise",
  "incidentId":"INC-81"
}
~~~

URI và schema trên chỉ là **ví dụ một operation nghiệp vụ**, không phải endpoint tiêu chuẩn của OAuth hoặc HTTP. Tổ chức có thể dùng giao diện admin, API revoke riêng hoặc cơ chế của issuer.

### 14.1. Những mức thu hồi có thể khác nhau

| Thao tác | Hệ quả trực tiếp | Điều chưa chắc xảy ra |
| --- | --- | --- |
| Vô hiệu hóa API key tại server tra cứu key | Request mới dùng key đó bị từ chối sau khi trạng thái revoke lan tới các verifier | Access token khác đã cấp từ key có thể vẫn còn hiệu lực |
| Thu hồi OAuth client secret | Client không dùng secret đó để xác thực cho lần cấp token mới | Các access token JWT đã cấp vẫn có thể còn hợp lệ |
| Thu hồi refresh token | Không thể đổi token mới bằng refresh token bị thu hồi sau khi trạng thái được áp dụng | Access token hiện tại có thể vẫn hoạt động |
| Vô hiệu hóa user/service account | Có thể chặn xác thực/cấp token mới, tùy hệ thống | Token tự chứa được cache offline có thể chưa bị chặn ngay |
| Loại bỏ khóa ký JWT khỏi trust source | Token ký bằng khóa đó không xác minh được sau khi cache cập nhật | Có thể làm gián đoạn nhiều client/token hợp lệ |
| Thu hồi chứng chỉ client | Có thể ngăn xác thực qua mTLS nếu verifier kiểm tra trạng thái revoke/trust đúng | Kết nối đã thiết lập hoặc cache có thể có độ trễ tác dụng |

**Thu hồi không đồng nghĩa xóa mọi dấu vết.** Bản ghi metadata, dấu audit, key ID và dữ liệu cần thiết để điều tra có thể được lưu theo chính sách. Secret material cần được bảo vệ và xóa/hủy theo thời hạn phù hợp.

### 14.2. Mục tiêu về độ trễ thu hồi

Một hợp đồng bảo mật nên xác định:

- Thời điểm credential được đánh dấu revoked ở issuer.
- Độ trễ tối đa trước khi **mọi verifier nằm trong phạm vi cam kết** ngừng chấp nhận.
- Cache key/token/introspection được làm mới ra sao.
- API ứng xử thế nào nếu không liên lạc được nguồn kiểm tra revocation.
- Cách xử lý kết nối dài hoặc phiên còn hoạt động.

Nếu hệ thống chỉ đồng bộ denylist mỗi 10 phút, không thể tuyên bố thu hồi tức thời. Con số phải dựa trên **kiến trúc và kiểm thử**, không suy ra từ việc database status đổi ngay.

### 14.3. Khi nào revoke ngay, khi nào rotate có overlap?

| Bối cảnh | Ưu tiên |
| --- | --- |
| Rotation định kỳ, **không có dấu hiệu lộ** | Tạo mới, chuyển dần, xác minh, sau đó revoke khóa cũ |
| Secret nghi bị lộ hoặc đã lộ | Cân nhắc **revoke/giới hạn ngay** để giảm thiệt hại, chấp nhận khả năng gián đoạn |
| Credential cấp nhầm quyền quá rộng | Thu hẹp quyền hoặc thay bằng credential đúng scope; xử lý credential cũ theo mức rủi ro |
| Service không còn hoạt động | Revoke credential, dọn quyền, giữ audit theo chính sách |
| Người sở hữu rời dự án | Chuyển owner, xác minh service account và rotate/revoke credential liên quan |

**Không kéo dài overlap chỉ để giữ uptime khi đã có dấu hiệu compromise nghiêm trọng.** Đây là quyết định cân bằng an toàn và sẵn sàng, cần escalation theo mức độ sự cố.

## 15. Xử lý HTTP 401, 403 và lỗi khi credential thay đổi

Một consumer có thể gặp:

| Status | Ý nghĩa phổ biến | Cách xử lý |
| --- | --- | --- |
| **401 Unauthorized** | Credential thiếu, không hợp lệ hoặc cần authentication | Xác định token hết hạn/đã revoke; refresh đúng flow nếu được hỗ trợ |
| **403 Forbidden** | Caller được nhận diện nhưng không được phép làm hành động này | Kiểm tra scope/role/resource/tenant; không tự đổi sang key quyền cao |
| **400/422** | Request cấp/rotate/revoke sai cú pháp hoặc vi phạm ràng buộc | Sửa request; không retry mù |
| **409 Conflict** | Operation không phù hợp trạng thái hiện tại, ví dụ rotation đang chạy | Đọc trạng thái credential/operation |
| **429 Too Many Requests** | Vượt rate limit | Backoff, xét `Retry-After`, chống refresh storm |
| **500/503/504** | Issuer/secret service/gateway có lỗi | Retry có giới hạn; tránh tạo nhiều credential ngoài ý muốn |

### 15.1. Ví dụ phản hồi bearer token hết hạn

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="payments", error="invalid_token"
Content-Type: application/problem+json

{
  "type":"https://api.example.com/problems/invalid-credential",
  "title":"Authentication failed",
  "status":401
}
~~~

Đây là **ví dụ**, `type`/`title` trong body do API quy định. Không nên trả body chứa token đã gửi, giá trị secret đúng, private key hoặc thuật toán quản trị nội bộ.

Với OAuth bearer usage, các quy tắc của `WWW-Authenticate` và lỗi như `invalid_token`/`insufficient_scope` cần tuân theo giao thức đang dùng. **401 không tự chứng minh token hết hạn**: có thể thiếu token, sai audience, issuer, chữ ký hoặc đã bị thu hồi.

### 15.2. Refresh token không phải phản ứng đúng cho mọi 401

Một client có thể thử **lấy access token mới** khi gặp 401 do token hết hạn và flow cho phép. Nhưng:

- Không retry vô hạn nếu token mới cũng bị từ chối.
- Không refresh bằng credential đã revoke.
- Không “nâng” scope hoặc dùng admin credential để vượt lỗi 403.
- Phân biệt lỗi **authorization** của resource với lỗi **authentication**.
- Với request gây tác dụng phụ, cần idempotency/trạng thái vì response thất lạc có thể xảy ra đồng thời với refresh.

## 16. Inventory và trách nhiệm sở hữu credential

Không thể luân chuyển/thu hồi an toàn một credential nếu không biết **ai đang dùng nó**.

Một credential inventory nên lưu metadata không nhạy cảm:

| Trường | Mục đích |
| --- | --- |
| `credentialId` / `keyId` | Định danh để audit và revoke |
| `ownerTeam`, `ownerService` | Biết ai chịu trách nhiệm |
| `environment`, `tenantScope` | Hạn chế blast radius |
| `issuer`, `authenticationMethod` | Biết phải rotate ở đâu |
| `scopes` / `resourceConstraints` | Kiểm tra quyền tối thiểu |
| `issuedAt`, `expiresAt` | Dự báo rotation |
| `lastUsedAt` và nguồn quan sát | Phát hiện key ít dùng hoặc đã bỏ |
| `consumerDeployments` | Xác định instance/job cần cập nhật |
| `rotationPolicy` | Chu kỳ, người phê duyệt, điều kiện revoke |
| `incidentContact` | Xử lý nhanh khi có nghi ngờ bị lộ |

`lastUsedAt` không nhất thiết chính xác tức thời nếu verifier gửi log không đồng bộ hoặc chỉ một số đường gọi được quan sát. Không nên thu hồi key dựa duy nhất vào “30 ngày không có log” nếu còn cron job chạy mỗi quý.

### 16.1. Tách môi trường để giảm phạm vi sự cố

Nếu một credential production xuất hiện trong log của staging, đó là dấu hiệu **phân vùng môi trường sai**. Nên cấu hình để:

- Staging không thể đọc secret production.
- Issuer kiểm tra environment/audience phù hợp.
- Gateway không cho token staging truy cập production.
- CI/CD service account chỉ có quyền tương ứng từng pipeline.

Một secret manager chung vẫn có thể an toàn nếu namespace, identity và policy phân vùng rõ.

## 17. Runbook luân chuyển định kỳ không gián đoạn

### 17.1. Tiền điều kiện

- Có owner và danh sách consumer.
- Provider hỗ trợ ít nhất hai credential song song hoặc có phương án migration khả thi.
- Credential mới có phạm vi quyền được kiểm tra.
- Có cảnh báo về 401/403, lỗi tác vụ nghiệp vụ, key ID được dùng.
- Có kế hoạch rollback phù hợp với chính sách bảo mật.

### 17.2. Các giai đoạn vận hành

| Giai đoạn | Hành động | Điều kiện chuyển bước |
| --- | --- | --- |
| **Prepare** | Kiểm tra usage và thời hạn; xác định consumer | Inventory đủ tin cậy |
| **Issue** | Cấp K-new | Lưu an toàn, policy đúng, không log plaintext |
| **Stage** | Phân phối K-new nhưng vẫn chấp nhận K-old | Các môi trường dùng đúng secret version |
| **Canary** | Chuyển một số instance | Request thành công, quyền đúng, không tăng lỗi |
| **Rollout** | Chuyển toàn bộ instance/job | Không còn nhóm consumer bị bỏ quên |
| **Observe** | Theo dõi usage của K-old, health & security | Đạt cửa sổ xác nhận đã định |
| **Revoke** | Tắt K-old | Không còn consumer hợp lệ phụ thuộc, hoặc có quyết định bảo mật ưu tiên |
| **Verify** | Kiểm tra K-old bị từ chối, K-new hoạt động | Audit và alert bình thường |

### 17.3. Rollback không phải luôn là bật lại khóa cũ

Nếu K-old **không bị compromise**, một số hệ thống có thể tạm quay lại key cũ trong giai đoạn overlap khi rollout K-new có lỗi, rồi sửa nguyên nhân.

Nếu K-old **đã bị lộ**, bật lại nó để khôi phục dịch vụ là quyết định nguy hiểm. Phương án phục hồi phải ưu tiên **cấp credential mới sạch**, khôi phục cấu hình consumer, cô lập phần bị ảnh hưởng và xác minh quyền.

### 17.4. Thời hạn chồng lấp và lịch trình

Giả sử:

~~~text
Ngày 1: tạo K-new, các service chấp nhận 2 key
Ngày 2: canary + triển khai các replica chính
Ngày 3: chuyển worker, cron, region dự phòng
Ngày 4: kiểm tra usage, gọi thử đường xử lý hiếm
Ngày 5: revoke K-old và kiểm chứng
~~~

Đây là **lịch minh họa**, không phải lịch khuyến nghị chung. Hệ thống có TTL, tần suất cron, rủi ro lộ và SLA khác nhau; chọn cửa sổ overlap phải dựa trên dữ liệu thực.

## 18. Runbook ứng phó khi nghi ngờ lộ secret

Rò rỉ secret có thể xuất hiện trong repository, build logs, monitoring, crash dump, support ticket, image, bản backup hoặc máy nhân viên.

### 18.1. Các bước chính

1. **Xác nhận và phân loại:** loại secret nào, thuộc service/tenant nào, quyền và môi trường ra sao, khi nào xuất hiện?
2. **Giới hạn thiệt hại:** revoke, disable, giảm scope hoặc cô lập môi trường theo mức độ khẩn cấp.
3. **Cấp credential thay thế:** dùng kênh phân phối sạch, không tái sử dụng secret cũ.
4. **Triển khai recovery:** cập nhật workload, loại bỏ config cũ, xử lý connection/session/token liên quan.
5. **Đánh giá access token đã phát:** một client secret bị lộ có thể đã dùng để lấy access token; phải xác định phạm vi revoke theo kiến trúc.
6. **Điều tra:** audit access, key usage, địa chỉ nguồn, thao tác bất thường, dữ liệu bị tác động và thời điểm.
7. **Khắc phục nguồn lộ:** sửa pipeline, log redaction, chính sách IAM hoặc credential distribution.
8. **Thông báo/escalation:** theo incident response, bảo mật và nghĩa vụ hợp đồng/pháp lý áp dụng.
9. **Xác minh sau khắc phục:** secret cũ bị từ chối, secret mới hoạt động, không còn đường lộ tương tự.

### 18.2. Chỉ xóa secret khỏi Git HEAD là chưa đủ

Một secret từng commit có thể còn ở **Git history, fork, mirror, pull request, CI cache, artifact và máy người khác**. Ngay cả khi đã loại bỏ khỏi branch hiện tại, phải coi secret đã lộ và **rotate/revoke**. Dọn history có thể giảm khả năng tìm lại nhưng **không làm credential cũ trở nên bí mật trở lại**.

### 18.3. Giữ bằng chứng mà không phát tán bí mật

Incident report nên dùng **key ID, dấu vết sử dụng và fingerprint an toàn**, không dán secret đầy đủ vào email/chat/ticket. Khi điều tra bắt buộc phải lưu bằng chứng nhạy cảm, cần kho lưu hạn chế quyền và thời hạn lưu theo chính sách.

### 18.4. Tác động của thu hồi tới độ tin cậy

Revoke sớm có thể khiến consumer hợp lệ nhận 401. Cần chuẩn bị:

- Cơ chế cập nhật credential mới được kiểm soát.
- Chế độ giảm tải, queue tạm thời hoặc thông báo lỗi rõ nếu downstream không thể xác thực.
- Cảnh báo khi tỷ lệ authentication failure tăng.
- Khả năng đối soát các request nghiệp vụ đã timeout hoặc đang chờ.

**Bảo mật và tính sẵn sàng phải được điều phối cùng nhau**, nhưng khi secret có dấu hiệu bị chiếm dụng, không thể trì hoãn vô hạn việc thu hồi chỉ để duy trì traffic.

## 19. Tác động của rotation/revocation lên request đang chạy

Giả sử Order Service phát lệnh tạo payment ngay khi access token gần hết hạn:

~~~mermaid
sequenceDiagram
    participant O as Order Service
    participant P as Payment API
    participant I as Identity Provider
    O->>P: POST create payment với token cũ
    P->>P: Xác thực và có thể commit
    P--xO: Response bị mất
    O->>I: Yêu cầu token mới
    I-->>O: Access token mới
    Note over O: Không biết POST trước có commit không
    O->>P: Tra cứu payment theo request/business ID
    P-->>O: Trạng thái có thẩm quyền
~~~

Token mới giải quyết **khả năng xác thực cho request tiếp theo**, nhưng **không giải quyết tự động** tính bất định của request trước đã commit chưa.

Nếu client gửi lại POST tạo payment với token mới mà không có idempotency, có thể tạo thanh toán trùng. Khi operation có tác dụng phụ:

- Gắn **business request ID** hoặc `Idempotency-Key` nếu API hỗ trợ.
- Tra cứu trạng thái khi response mất.
- Retry có giới hạn, backoff/jitter và deadline.
- Không gắn kết logic “token hết hạn” với kết luận “operation thất bại”.
- Kiểm tra xử lý lại trên các phiên bản identity khác nhau.

### 19.1. Long-lived connections và streams

Với WebSocket, gRPC stream hoặc connection dài:

- Xác thực có thể diễn ra ở **thời điểm thiết lập** hoặc mỗi message, tùy giao thức/hệ thống.
- Rotation credential trong secret manager không tự đóng mọi connection cũ.
- Thu hồi có thể cần cơ chế **disconnect/re-authenticate**, session expiry hoặc push policy update.
- Không được tuyên bố “revoke tức thời chặn mọi session” nếu server chỉ kiểm tra token một lần khi kết nối.

## 20. Thiết kế hợp đồng quản trị credential

Một API quản trị credential cần tránh trả plaintext secret trong các request đọc thông thường.

### 20.1. Tạo credential

~~~http
POST /v1/service-credentials HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/json
Idempotency-Key: issue-orders-payments-01

{
  "ownerService":"orders-production",
  "environment":"production",
  "scopes":["payments:create","payments:read"],
  "expiresAt":"2027-02-27T08:00:00Z"
}
~~~

Một response minh họa trong kênh bảo mật và được kiểm soát:

~~~http
HTTP/1.1 201 Created
Location: /v1/service-credentials/cred-02
Content-Type: application/json
Cache-Control: no-store

{
  "id":"cred-02",
  "status":"active",
  "secret":"<one-time-secret-redacted>",
  "expiresAt":"2027-02-27T08:00:00Z"
}
~~~

Trong ví dụ, `secret` chỉ là **placeholder**, không phải giá trị thật. Nếu thiết kế trả secret trong body tạo, phải hạn chế quyền gọi và truy cập response, không cache, không log, và chỉ cho xem đúng một lần. Các hệ thống bảo mật hơn có thể **tạo secret trực tiếp trong kho bảo mật hoặc trả tham chiếu**, không đưa material vào ứng dụng quản trị.

### 20.2. Đọc metadata

~~~http
GET /v1/service-credentials/cred-02 HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id":"cred-02",
  "ownerService":"orders-production",
  "status":"active",
  "scopes":["payments:create","payments:read"],
  "expiresAt":"2027-02-27T08:00:00Z"
}
~~~

**Không trả lại secret** trong GET. Nếu mất secret mà không thể lấy lại, consumer phải phát hành/rotate credential mới theo quy trình.

### 20.3. Revoke là operation có quyền cao

~~~http
POST /v1/service-credentials/cred-02/revocations HTTP/1.1
Host: identity.example.com
Authorization: Bearer <admin-token-redacted>
Content-Type: application/json

{"reason":"decommissioned"}

HTTP/1.1 202 Accepted
Location: /v1/credential-operations/OP-91
Content-Type: application/json

{"operationId":"OP-91","state":"running"}
~~~

Ví dụ dùng **202** vì thu hồi còn phải phát tán trạng thái tới nhiều verifier. Nếu server hoàn tất thu hồi đồng bộ trong phạm vi cam kết, một response 200/204 có thể phù hợp. **Không trả 204 với lời ngầm hiểu “mọi hệ thống đã ngừng nhận token” khi propagation còn đang diễn ra**.

Với operation bất đồng bộ, status monitor phải công bố **pending, succeeded, failed**, tiến độ/độ trễ và cách xử lý nếu worker ngừng.

### 20.4. Chống gọi trùng cấp phát và thu hồi

Request tạo credential do mạng mất response có thể đã thành công nhưng client không nhận được secret. Nếu retry tạo với một khóa idempotency mới, có thể sinh nhiều credential hoạt động không ai theo dõi.

API cần cân nhắc:

- `Idempotency-Key` và cách trả lại kết quả khi retry cùng yêu cầu.
- Vì secret chỉ hiển thị một lần, cơ chế **replay response nhạy cảm** phải được thiết kế rõ hoặc trả metadata/operation và yêu cầu cấp mới có kiểm soát.
- Credential phát hành nhưng không được consumer nhận có được tự hết hạn hoặc tự động revoke không?
- Revoke lặp có trả trạng thái ổn định hay tạo nhiều tác vụ?
- Ai được phép xem metadata và history của credential?

Không để việc hỗ trợ idempotency trở thành cơ chế **tiết lộ lại secret** cho caller không còn quyền.

## 21. OpenAPI và mã lỗi giúp consumer triển khai chính xác

### 21.1. Định nghĩa security scheme

OpenAPI có thể mô tả các cách xác thực:

~~~yaml
components:
  securitySchemes:
    BearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
    ServiceApiKey:
      type: apiKey
      in: header
      name: X-API-Key
    ClientCredentials:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://identity.example.com/oauth2/token
          scopes:
            payments:create: Create payments
            payments:read: Read payment status
paths:
  /v1/payments:
    post:
      security:
        - ClientCredentials:
            - payments:create
      responses:
        '201':
          description: Payment created
        '401':
          description: Authentication required or invalid token
        '403':
          description: Insufficient authorization
~~~

Đây là **đoạn ví dụ rút gọn**. Khi triển khai, cần ghi rõ endpoint nào thực sự dùng bearer, API key hay OAuth client credentials. `bearerFormat: JWT` là **gợi ý tài liệu**, không buộc token phải là JWT nếu hệ thống cấp opaque token. Các scope và mã lỗi phải khớp resource server thực tế.

### 21.2. Không đưa secret thật vào OpenAPI examples

Ví dụ đúng hướng:

~~~http
Authorization: Bearer <token-redacted>
~~~

Không đưa API key production hoặc private key vào `example`, Postman collection, test fixture hoặc file sinh tài liệu. Secret dùng cho tự động kiểm thử phải thuộc **môi trường test**, có TTL và lưu trong kho bí mật của CI.

### 21.3. Các lỗi quản lý credential cần mã ổn định

| Mã ứng dụng minh họa | Ý nghĩa | Hành vi consumer |
| --- | --- | --- |
| `CREDENTIAL_EXPIRED` | Credential quá thời hạn | Lấy credential mới theo flow |
| `CREDENTIAL_REVOKED` | Credential chủ động bị vô hiệu | Dừng dùng, kiểm tra incident/policy |
| `INSUFFICIENT_SCOPE` | Không có quyền cho thao tác | Không retry với credential hiện tại |
| `ROTATION_IN_PROGRESS` | Có tác vụ rotation chưa hoàn tất | Đọc trạng thái operation, tránh tạo trùng |
| `SECRET_VERSION_STALE` | Workload còn dùng version cũ không còn chấp nhận | Reload/refresh theo policy |
| `ISSUER_TEMPORARILY_UNAVAILABLE` | Không lấy token mới được | Backoff, cache trong giới hạn cho phép, không fail-open |

Các mã này là **ví dụ custom application codes**, không phải danh sách chuẩn HTTP/OAuth. Đặc biệt, không phải resource API nào cũng nên tiết lộ sự khác biệt giữa “key tồn tại nhưng revoked” và “key không hợp lệ” cho caller bên ngoài; thông tin chi tiết có thể nằm trong audit nội bộ.

## 22. Kiểm thử vòng đời secret từ đầu đến cuối

Một bài kiểm thử chỉ gọi API thành công với key mới là chưa đủ. Cần chứng minh cả **rotation, revoke, cache propagation, failure và recovery**.

| Kịch bản | Kết quả cần kiểm tra |
| --- | --- |
| Cấp credential đúng service và scope | Chỉ identity đã được cấp có quyền cần thiết |
| Cấp credential với quyền vượt mức cho phép | Bị từ chối theo chính sách |
| API key có entropy và lưu trữ phù hợp | Không dùng key dự đoán được, không lưu plaintext ngoài nơi cần thiết |
| GET metadata credential | Không trả secret thô |
| Secret đi qua logs/traces/errors | Được redact, không xuất hiện trong access log hoặc exception |
| Workload staging thử dùng secret production | Bị chặn bởi phân vùng identity/policy |
| K-new được cấp khi K-old còn hiệu lực | Cả hai hoạt động nếu overlap được hỗ trợ và công bố |
| Một số instance đã chuyển, số khác chưa | Health, key usage, lỗi auth được giám sát đúng |
| Thu hồi K-old sau rollout | K-old bị từ chối trong thời hạn propagation đã cam kết |
| Workload giữ cached secret cũ | Tự refresh hoặc báo lỗi theo policy, không dùng fallback trái phép |
| JWT ký bằng key A khi issuer đã chuyển sang B | Token A còn hợp lệ trong overlap theo chính sách |
| Xóa A khỏi JWKS quá sớm | Test phát hiện lỗi 401 bất thường, không đưa vào rollout |
| Thu hồi client secret nhưng access token đã phát còn hạn | Kiểm thử đúng thực tế token revocation, không tuyên bố tức thời sai |
| mTLS certificate hết hạn hoặc không đúng identity | Handshake/authz bị từ chối |
| Revoke khi đang có gRPC stream dài | Stream bị ngắt hoặc re-auth theo contract, đo độ trễ tác dụng |
| Issuer/secret manager tạm unavailable | Backoff/deadline đúng, không fail-open |
| Hai worker refresh token đồng thời | Không gây token family reuse sai ngoài chính sách |
| Response cấp credential bị mất | Không tạo credential không ai quản lý hoặc tiết lộ lại trái quyền |
| Secret bị đưa vào commit/test artifact | Phát hiện rò rỉ, kích hoạt rotate/revoke và cleanup |
| Token hết hạn giữa request nghiệp vụ | Không nhầm auth failure với kết quả commit của nghiệp vụ |
| Quyền caller bị thu hồi | Không được dùng key ID hoặc credential metadata để vượt quyền |

### 22.1. Kiểm thử canary rotation

Một kịch bản thực hành:

1. Tạo `K-new` trong môi trường test.
2. Bật overlap để verifier nhận `K-old` và `K-new`.
3. Chuyển một instance sang `K-new`.
4. Xác minh cả endpoint đọc và ghi hoạt động đúng scope.
5. Chuyển mọi instance, worker định kỳ và vùng dự phòng.
6. Theo dõi usage ID của `K-old`; thử gọi bằng K-old trong test.
7. Revoke K-old.
8. Xác nhận K-old bị từ chối, K-new thành công, logs không có secret.
9. Khởi động lại workload từ backup/config cũ để chắc chắn không vô tình hồi sinh credential đã revoke.

### 22.2. Kiểm thử tình huống incident

Trong **môi trường test**, cố ý mô phỏng việc một credential giả định xuất hiện trong log:

- Phát hiện bằng secret scanning/redaction check.
- Ghi nhận incident ID và credential ID.
- Thu hồi giả định theo policy.
- Phát credential mới và triển khai.
- Đo thời gian từ lúc revoke tới lúc request dùng credential cũ bị từ chối ở mọi verifier thuộc phạm vi kiểm thử.
- Kiểm tra không có đường truy xuất lại plaintext credential từ API metadata.

Không đưa **secret thật** vào test logs để thử công cụ phát hiện.

## 23. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Một API key chung cho mọi service và tenant | Không tách quyền, khó revoke, blast radius lớn | Cấp identity/credential riêng |
| Key tạo từ timestamp hoặc chuỗi dễ đoán | Có nguy cơ brute force | Dùng CSPRNG, entropy đủ |
| Hardcode secret trong repository/image | Dễ rò qua Git, artifact, fork | Dùng secret manager và workload identity |
| Đặt token trong URL query | Lộ qua logs, history, referrer | Dùng header theo hợp đồng |
| Cho mọi workload quyền đọc mọi secret | Một service bị chiếm ảnh hưởng toàn hệ thống | Least privilege + namespace/policy |
| Lưu API key plaintext dù chỉ cần xác minh | Tăng thiệt hại nếu DB rò rỉ | Lưu verifier một chiều với key ngẫu nhiên |
| Dùng SHA-256 đơn giản cho mật khẩu người dùng | Dễ bị thử đoán offline | Password hashing chuyên dụng, salt/cost |
| Nghĩ env var tự động an toàn | Có thể lộ ở logs/debug/deployment | Kiểm soát runtime, logs, quyền và refresh |
| Rotation đổi key mới rồi revoke key cũ ngay | Worker cũ nhận 401 | Overlap có giới hạn, rollout và audit usage |
| Overlap không có ngày kết thúc | Nhiều secret hoạt động không cần thiết | Deadline và điều kiện revoke |
| Bật lại credential bị compromise khi lỗi rollout | Kéo dài khả năng bị lạm dụng | Cấp credential sạch, incident recovery |
| Gỡ public key cũ khỏi JWKS khi token cũ còn sống | JWT hợp lệ bị từ chối | Công bố cả hai khóa qua cửa sổ cần thiết |
| Nghĩ revoke refresh token làm access JWT mất hiệu lực ngay | Resource server còn chấp nhận token | Thiết kế access token TTL/revocation phù hợp |
| Không kiểm tra `aud`/`iss` hoặc trust source của JWT | Có nguy cơ chấp nhận token sai đối tượng | Verify đầy đủ token và scope |
| Mỗi 401 đều tự dùng admin key | Vượt nguyên tắc quyền tối thiểu | Phân biệt authn/authz, refresh đúng flow |
| Không đo propagation khi revoke | Tuyên bố thu hồi tức thời sai thực tế | Định nghĩa và test revocation latency |
| Credential rotation không xét cron/DR | Một số job ngừng sau nhiều ngày | Inventory consumer đầy đủ |
| Mất response tạo key và retry không kiểm soát | Nhiều key “mồ côi” đang hiệu lực | Operation ID/idempotency và cleanup |
| Không kiểm tra quyền ở endpoint quản trị key | Lộ hoặc revoke key của tenant khác | Object-level authorization và audit |

## 24. Bài tập tình huống

### Bài 1 — Danh tính dùng chung

Ba dịch vụ `orders`, `reports` và `support` dùng cùng một API key có quyền `payments:*`. Vì sao điều này nguy hiểm và nên thay thế ra sao?

**Gợi ý:** Không phân biệt được hành động từng service, scope quá rộng và không revoke riêng được. Cấp identity/credential riêng theo môi trường và quyền tối thiểu, có owner/audit.

### Bài 2 — Mất credential khỏi repository

Một API key production từng được commit vào Git rồi đã được xóa khỏi nhánh hiện tại. Có thể tiếp tục dùng vì “không ai còn thấy file” không?

**Gợi ý:** Không. Key có thể nằm trong history, fork và cache. Coi như đã lộ, rotate/revoke, xử lý nguồn lộ và điều tra usage.

### Bài 3 — Rotation không downtime

Server chỉ cho duy nhất một API key hiệu lực; client chạy ở 20 pod và 5 cron job. Có thể cam kết zero-downtime rotation chỉ bằng cách đổi secret manager current version không?

**Gợi ý:** Không. Pod/job có thể cache key cũ, provider không nhận đồng thời hai key. Cần kiến trúc danh tính song song, lịch bảo trì hoặc đổi loại xác thực.

### Bài 4 — JWKS và token cũ

Issuer đã chuyển từ private key A sang B để ký JWT mới. Nếu lập tức xóa public key A khỏi JWKS, chuyện gì xảy ra?

**Gợi ý:** Access token còn hạn ký bằng A có thể không xác minh được sau khi verifier refresh JWKS, dẫn tới 401. Giữ public key A trong cửa sổ chấp nhận phù hợp trừ khi chủ động revoke khẩn cấp.

### Bài 5 — Thu hồi client secret

Một confidential client bị revoke `client_secret`. Resource API dùng JWT self-contained xác minh offline và các token cũ còn 10 phút. Thu hồi secret có bảo đảm chặn ngay mọi request không?

**Gợi ý:** Không. Token đã phát hành có thể tiếp tục được chấp nhận đến expiry nếu resource server không tra cứu revocation. Cần cơ chế vô hiệu token phù hợp hoặc chấp nhận cửa sổ còn hiệu lực đã công bố.

### Bài 6 — Phân biệt 401 và 403

Client đã có token hợp lệ với scope `payments:read`, nhưng gọi tạo refund. Nên lấy lại token cùng scope vô hạn lần hay sửa quyền?

**Gợi ý:** Không retry vô hạn. Đây là vấn đề authorization; xác định `refunds:create` có được cấp cho principal theo chính sách không. Không dùng credential mạnh hơn không được ủy quyền.

### Bài 7 — Secret manager tạm lỗi

Ứng dụng đang hoạt động, secret manager không truy cập được trong vài phút. Có nên tự động bỏ kiểm tra token để duy trì uptime?

**Gợi ý:** Không fail-open. Có thể dùng cache credential còn hợp lệ theo policy, backoff, deadline, chế độ giảm tải; không chấp nhận token bất kỳ hoặc key đã bị revoke.

### Bài 8 — Request payment và token hết hạn

Client gửi POST thanh toán, response mất. Client nhận token mới rồi gửi lại bằng một idempotency key khác. Rủi ro là gì?

**Gợi ý:** Request đầu có thể đã commit; retry với ý định/khóa mới có thể tạo payment trùng. Cần tra cứu kết quả hoặc retry cùng idempotency contract.

### Bài 9 — Refresh token rotation đồng thời

Hai thread của một client cùng dùng RT-1 để refresh. Thread đầu nhận RT-2, thread sau nhận lỗi reuse. Tại sao?

**Gợi ý:** Provider có thể vô hiệu RT-1 sau lần đầu; lần thứ hai bị xem là dùng lại token. Cần phối hợp refresh, lưu RT-2 bền vững và xử lý recovery theo issuer.

### Bài 10 — API GET trả secret

API tạo credential chỉ hiển thị secret một lần, nhưng endpoint GET metadata lại trả cả `secret` cho quản trị viên. Có vấn đề gì?

**Gợi ý:** Tăng đường rò qua UI/log/account. GET nên trả metadata, không phải secret thô; nếu mất key, cấp/rotate theo quy trình.

### Bài 11 — mTLS đã đủ phân quyền?

Một client trình bày certificate được CA tin cậy ký. Có thể cho phép client gọi mọi endpoint vì TLS handshake thành công không?

**Gợi ý:** Không. Phải kiểm tra certificate identity, trust policy và authorization theo resource/operation/tenant.

### Bài 12 — Thu hồi token trong kết nối dài

Một gRPC stream xác thực token duy nhất khi mở. Issuer revoke token sau đó, nhưng stream vẫn tồn tại hai giờ. Có phù hợp với lời hứa “thu hồi trong 30 giây” không?

**Gợi ý:** Không nếu stream vẫn thực hiện thao tác trái phép. Cần cơ chế reauth/disconnect hoặc kiểm tra quyền định kỳ/thao tác phù hợp với SLA đã công bố.

## 25. Checklist thiết kế vòng đời thông tin bí mật

- [ ] Đã phân biệt **identity, credential, secret, authentication và authorization**; không coi client ID/public key là secret.
- [ ] Mỗi service, tenant và môi trường có **phạm vi credential hợp lý**, owner rõ và quyền tối thiểu.
- [ ] Issuer sử dụng **CSPRNG/nguồn khóa mật mã phù hợp**; không cấp key dễ đoán.
- [ ] Secret được cấp qua kênh xác thực, mã hóa, có kiểm soát người được xem và không nằm trong source control.
- [ ] Giá trị API key/secret tĩnh **không xuất hiện** trong logs, traces, exception, URL hay tài liệu API.
- [ ] Secret manager/KMS/HSM/workload identity được chọn theo nhu cầu; không đánh đồng mã hóa với quản trị quyền.
- [ ] API key ngẫu nhiên được lưu verifier an toàn khi có thể; mật khẩu người dùng dùng **password hashing chuyên dụng**.
- [ ] Client sử dụng HTTPS/TLS, kiểm tra origin, issuer, audience, scope và object-level authorization.
- [ ] Có **inventory credential** gồm key ID, owner, consumer, scope, environment, expiry và rotation policy.
- [ ] Có lịch hết hạn và khả năng **refresh tự động** với retry/backoff/jitter, không tạo refresh storm.
- [ ] Rotation có **overlap giới hạn** hoặc phương án bảo trì rõ nếu provider chỉ hỗ trợ một key.
- [ ] Workload cache/reload/rolling restart đã được kiểm tra; cron, batch, DR và worker chạy lâu không bị bỏ quên.
- [ ] Với JWT/JWKS, đã phân biệt **rotation khóa ký và revocation access token**; có giai đoạn giữ public key cũ cần thiết.
- [ ] Với refresh token, có lưu trữ an toàn, cập nhật token mới và xử lý reuse/concurrency theo issuer.
- [ ] Revocation có **độ trễ lan truyền được đo**, quy tắc cache và xử lý session/stream dài.
- [ ] Có runbook **compromise**: giới hạn thiệt hại, revoke, reissue, điều tra, khắc phục nguồn lộ, xác minh.
- [ ] Không dùng phương án rollback bằng credential bị lộ khi không còn an toàn.
- [ ] API quản trị credential không trả secret trong GET metadata; thao tác cấp/revoke có quyền, audit và idempotency phù hợp.
- [ ] Client phân biệt **401, 403, 429, lỗi issuer và lỗi nghiệp vụ**, không tự nâng quyền hoặc retry vô hạn.
- [ ] Thao tác nghiệp vụ sau token refresh vẫn có **idempotency/đối soát** khi response trước bị mất.
- [ ] Monitoring ghi nhận key ID/scope/operation và tình trạng rotation mà **không ghi secret thô**.
- [ ] Có kiểm thử tích hợp cho issue → use → rotate → revoke → reject, cùng expiry, failover, cache, leak và quyền.

---

**Ghi nhớ:** Thông tin bí mật dùng để xác thực API phải được quản lý xuyên suốt **cấp phát → phân phối → lưu giữ → sử dụng → luân chuyển → thu hồi**. Cấp credential cần gắn với **một danh tính rõ ràng, quyền tối thiểu và thời hạn hợp lý**; lưu secret qua cơ chế bảo vệ và truy xuất được kiểm soát; rotation phải tính đến **mọi consumer, cache và cửa sổ chồng lấp**; revocation phải có **phạm vi và độ trễ hiệu lực được hiểu đúng**. Quan trọng nhất, **đổi hoặc thu hồi secret không tự giải quyết kết quả bất định của các request nghiệp vụ đang chạy**: hợp đồng tích hợp vẫn cần idempotency, kiểm tra quyền, đối soát và giám sát để vừa an toàn vừa đáng tin cậy.
