# Cache và làm mới access token theo thời hạn

Trong mô hình machine-to-machine (M2M), một service thường gọi API của service khác mà không có người dùng tương tác trực tiếp. Service lấy access token từ authorization server bằng cơ chế cấp quyền phù hợp, thường là Client Credentials Grant khi workload hành động bằng danh tính của chính nó. Access token có thời hạn hữu hạn; service cần tái sử dụng token còn hiệu lực và lấy token mới khi token sắp hết hạn.

Cache access token giúp giảm số lần gọi token endpoint, giảm độ trễ và tránh tạo tải không cần thiết lên authorization server. Cache sai cách có thể gây lỗi xác thực, cấp nhầm quyền giữa tenant hoặc service, dùng token đã hết hạn, hoặc làm lộ bearer credential. Vì vậy, cache phải gắn token với đúng ngữ cảnh cấp quyền, thời hạn và danh tính workload.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, bài học này giải thích cách đọc thời hạn token, xây dựng cache key, làm mới trước hạn, đồng bộ nhiều request và xử lý lỗi. Các nguyên tắc áp dụng cho service, worker, API gateway và workload trên nhiều nền tảng; không phụ thuộc Java hoặc Spring Security.

## Vì sao M2M cần cache access token?

Giả sử order-service cần gọi inventory-api để kiểm tra số lượng hàng. Nếu mỗi request nghiệp vụ đều yêu cầu token mới, hệ thống sẽ:

- Gửi nhiều request lặp lại đến token endpoint dù token cũ vẫn còn hiệu lực.
- Tăng độ trễ của luồng nghiệp vụ do phải chờ authorization server.
- Tạo tải đột biến khi nhiều instance khởi động hoặc cùng nhận lưu lượng.
- Tăng nguy cơ bị giới hạn tốc độ hoặc phụ thuộc quá mức vào khả năng sẵn sàng của authorization server.

Service có thể lưu access token trong cache đến gần thời điểm hết hạn, sau đó lấy token mới. Cache không làm thay đổi quyền của token: resource server vẫn xác minh token, audience, scope và quyền truy cập đối tượng trên từng request.

~~~mermaid
sequenceDiagram
    participant S as Order service
    participant C as Token cache
    participant AS as Authorization server
    participant API as Inventory API
    S->>C: Tìm token theo resource và scope
    alt Token còn đủ thời gian sử dụng
        C-->>S: Trả access token đang cache
    else Token thiếu hoặc sắp hết hạn
        S->>AS: Client Credentials token request
        AS-->>S: access_token và expires_in
        S->>C: Lưu token với TTL an toàn
        C-->>S: Xác nhận lưu
    end
    S->>API: Request với Bearer access token
    API-->>S: Kết quả API
~~~

## Đọc expires_in và xác định thời điểm hết hạn

Token response OAuth 2.0 thường có trường **expires_in**, biểu thị thời gian sống của access token tính bằng giây kể từ thời điểm phát hành. Ví dụ:

~~~json
{
  "access_token": "<redacted>",
  "token_type": "Bearer",
  "expires_in": 3600,
  "scope": "inventory.read"
}
~~~

Giá trị expires_in là 3.600 giây trong ví dụ. Client nên dựa vào metadata token response và hợp đồng của authorization server để xác định TTL. Không nên mặc định mọi access token đều sống một giờ hoặc tự suy đoán thời hạn nếu trường này vắng mặt.

Thời điểm hết hạn ước tính:

~~~
expires_at = token_received_at + expires_in
usable_until = expires_at - safety_margin
~~~

Trong đó safety_margin là khoảng dự phòng để bù độ lệch đồng hồ, độ trễ mạng, thời gian xếp hàng và thời gian xử lý request. Ví dụ, nếu token có expires_in là 3.600 giây và chính sách dự phòng là 60 giây, cache ngừng cấp token đó cho request mới sau khoảng 3.540 giây. Giá trị dự phòng phải được chọn theo độ lệch thời gian và độ trễ thực tế của hệ thống; không nên đặt quá lớn một cách tùy tiện.

Với cache trong cùng tiến trình, có thể dùng đồng hồ monotonic để đo khoảng thời gian đã trôi qua, tránh việc đồng hồ hệ thống bị chỉnh lùi hoặc tiến làm sai phép tính TTL. Khi cần lưu mốc thời gian giữa nhiều máy, dùng thời gian UTC đồng bộ và áp dụng khoảng dự phòng thống nhất. Luôn thống nhất đơn vị giây và mili giây tại ranh giới API.

Không phải access token nào cũng là JWT. Client M2M nên xem access token là chuỗi opaque và dùng expires_in theo token response. Không tự giải mã token để tìm exp, không suy đoán cấu trúc token và không dùng claim chưa được profile/hợp đồng xác định. Resource server mới là thành phần xác minh access token theo định dạng và chính sách của nó.

Nếu authorization server không trả expires_in, client phải làm theo tài liệu hoặc hợp đồng riêng đã được công bố. Nếu không có thông tin thời hạn đáng tin cậy, không tự đặt TTL dài; cần cấu hình rõ ràng với nhà cung cấp hoặc vận hành.

## Cache key phải phản ánh ngữ cảnh cấp token

Không dùng một cache entry chung cho mọi API hoặc mọi workload. Token được cấp cho một client, một resource/audience và một tập quyền nhất định. Cache key cần phân biệt các ngữ cảnh có thể làm thay đổi quyền hoặc khả năng sử dụng token.

Một cache key có thể bao gồm:

| Thành phần | Lý do cần phân biệt |
|---|---|
| Issuer hoặc authorization server | Tránh dùng token của một nhà phát hành tại hệ thống tin cậy khác |
| Client ID / workload identity | Mỗi workload có quyền và credential riêng |
| Resource hoặc audience | Token cho inventory-api không được dùng thay token cho billing-api |
| Scope đã được cấp | Token có inventory.read không thay thế token cần inventory.write |
| Tenant hoặc security domain | Tránh dùng token của tenant này cho tenant khác |
| Subject/actor nếu token đại diện người dùng hoặc delegation | Phân biệt quyền theo người dùng và chuỗi ủy quyền |
| Ràng buộc người giữ token | Token gắn với DPoP key hoặc chứng thư mTLS chỉ dùng trong đúng ngữ cảnh khóa/chứng thư |
| Phiên bản credential hoặc cấu hình client khi cần | Tránh tiếp tục dùng entry gắn với credential đã bị thay thế hoặc thu hồi |

Ví dụ, order-service cần hai token:

- Token A: audience https://api.example.test/inventory, scope inventory.read.
- Token B: audience https://api.example.test/billing, scope billing.invoice.read.

Hai token phải có cache entry riêng. Không lưu token A dưới một key chung như service-access-token rồi trả cho mọi API. Nếu scope được cấp khác với scope yêu cầu, cache phải lưu và kiểm tra scope thực tế theo token response/hợp đồng; không giả định OP luôn cấp đúng toàn bộ scope yêu cầu.

Với delegated access hoặc token đại diện người dùng, cache key còn phải gắn với subject/actor và ngữ cảnh grant. Không dùng token của một người dùng để xử lý request của người dùng khác. Với M2M thuần Client Credentials, workload identity và resource/scope thường là các thành phần trọng yếu.

## Quy trình lấy và cache token

Một quy trình cơ bản cho service dùng Client Credentials:

1. Service xác định issuer, client registration, resource/audience và scope cần thiết cho thao tác.
2. Service tạo cache key từ ngữ cảnh cấp token.
3. Service tìm entry tương ứng. Nếu token còn đủ thời gian sử dụng và có quyền phù hợp, service dùng lại token.
4. Nếu chưa có token hoặc token sắp hết hạn, service gọi token endpoint qua TLS bằng phương thức client authentication đã đăng ký.
5. Service kiểm tra token response, lấy access_token, token_type, expires_in và scope nếu có.
6. Service tính TTL an toàn bằng cách trừ safety margin, rồi lưu token với đúng cache key.
7. Service gửi access token đến resource server đúng audience qua Authorization header.
8. Khi entry đến ngưỡng làm mới, service lấy token mới và thay entry theo cách an toàn.

Ví dụ request Client Credentials ở mức khái quát:

~~~http
POST /token HTTP/1.1
Host: identity.example.test
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-authentication>

grant_type=client_credentials&scope=inventory.read&resource=https%3A%2F%2Fapi.example.test%2Finventory
~~~

Tham số resource chỉ dùng khi authorization server hỗ trợ Resource Indicators hoặc cơ chế tương ứng. Client phải dùng đúng endpoint, audience/resource và phương thức xác thực đã đăng ký. Không đặt client secret trong URL, không ghi request chứa credential vào log.

Token request có thể dùng client_secret_basic, private_key_jwt, mutual TLS hoặc phương thức khác do authorization server hỗ trợ. Với workload có thể quản lý khóa, xác thực bằng private key hoặc chứng thư thường tránh việc chia sẻ một secret tĩnh giữa nhiều instance. Dù dùng phương thức nào, credential phải được bảo vệ và tách biệt giữa các môi trường.

## Làm mới trước hạn, không đợi token hết hạn

Nếu service chỉ làm mới sau khi token đã hết hạn, request đúng thời điểm hết hạn có thể thất bại. Nếu làm mới quá sớm, hệ thống tạo nhiều token không cần thiết. Cách cân bằng là refresh-ahead: bắt đầu lấy token mới khi thời gian còn lại thấp hơn một ngưỡng đã định.

Ví dụ:

~~~
remaining = usable_until - now

if token_missing or remaining <= refresh_threshold:
    obtain_new_access_token()
else:
    use_cached_access_token()
~~~

Ngưỡng làm mới có thể dựa trên tỷ lệ TTL hoặc một khoảng thời gian tối thiểu phù hợp với độ trễ. Thêm jitter ngẫu nhiên nhỏ giúp các instance không cùng làm mới tại một thời điểm. Ví dụ, nếu nhiều instance cùng khởi động và cùng nhận token TTL 10 phút, jitter tránh việc tất cả đồng loạt gọi token endpoint đúng phút thứ 9.

Không nên xóa token đang còn hiệu lực chỉ vì bắt đầu refresh. Nếu refresh request tạm thời thất bại nhưng token cũ vẫn còn đủ thời gian và chưa bị thu hồi, service có thể tiếp tục dùng token cũ theo chính sách. Tuy nhiên, không được dùng token sau thời điểm an toàn hoặc khi có dấu hiệu token đã bị thu hồi/không hợp lệ.

## Chống nhiều request cùng làm mới token

Khi một token gần hết hạn, nhiều request có thể cùng phát hiện và gọi token endpoint. Nếu có 100 request đồng thời, hệ thống có thể tạo 100 token mới cho cùng một cache key. Hiện tượng này thường được gọi là refresh stampede hoặc thundering herd.

Dùng cơ chế single-flight hoặc khóa theo cache key:

1. Request đầu tiên nhận thấy token cần làm mới và giành quyền refresh cho key đó.
2. Các request còn lại chờ kết quả hoặc tiếp tục dùng token cũ nếu token vẫn đủ thời gian và chính sách cho phép.
3. Request giữ khóa gọi token endpoint và cập nhật cache.
4. Sau khi cập nhật, các request chờ đọc lại entry mới.
5. Nếu refresh thất bại, giải phóng khóa và áp dụng retry/backoff có giới hạn.

Trong một tiến trình, mutex hoặc promise/future dùng chung có thể đủ. Trong hệ thống nhiều replica, khóa phân tán hoặc cơ chế điều phối tương đương có thể cần thiết. Khóa phải có timeout và cơ chế phục hồi nếu instance giữ khóa bị dừng đột ngột. Không giữ khóa vô thời hạn khi token endpoint chậm hoặc mất kết nối.

~~~mermaid
flowchart TD
    A[Request cần gọi API] --> B[Đọc cache theo key]
    B --> C{Token còn đủ TTL?}
    C -- Có --> D[Dùng token cache]
    C -- Không --> E[Giành single-flight lock]
    E --> F{Instance khác đã refresh?}
    F -- Có --> G[Đọc lại cache]
    F -- Chưa --> H[Gọi token endpoint]
    H --> I{Lấy token thành công?}
    I -- Có --> J[Lưu token và TTL an toàn]
    I -- Không --> K[Backoff và xử lý lỗi]
    J --> D
    G --> D
~~~

## Client Credentials và refresh token là hai cơ chế khác nhau

Trong M2M thuần dùng Client Credentials Grant, service thường lấy access token mới bằng cách gửi lại client authentication và yêu cầu token tại token endpoint. Theo OAuth 2.0, authorization server không nên phát hành refresh token cho Client Credentials Grant. Vì vậy, service không nên thiết kế cache dựa trên giả định sẽ luôn có refresh token.

Phân biệt:

| Cơ chế | Cách lấy token mới | Ngữ cảnh thường gặp |
|---|---|---|
| Client Credentials | Gửi lại yêu cầu grant_type=client_credentials với client authentication | Workload hành động bằng danh tính của chính service |
| Refresh Token Grant | Gửi grant_type=refresh_token cùng refresh token đến token endpoint | Client có grant/ủy quyền phù hợp, thường gắn với người dùng hoặc chính sách cấp refresh token |

Nếu authorization server trả refresh token trong một tình huống M2M đặc thù, client chỉ sử dụng theo hợp đồng đã công bố. Không tự chuyển đổi giữa hai grant hoặc giả định refresh token có thể dùng ở mọi client.

Với Client Credentials, cache token giúp tránh gọi lại token endpoint cho mỗi request. Khi token sắp hết hạn, service xác thực lại chính mình và yêu cầu access token mới. Đây là lấy token mới bằng grant Client Credentials, không phải refresh token rotation.

## Xử lý lỗi từ token endpoint và resource server

Không phải mọi lỗi API đều có nghĩa access token hết hạn. Cần phân biệt lỗi xác thực token, lỗi quyền và lỗi hạ tầng:

| Phản hồi/tình huống | Cách xử lý |
|---|---|
| Token endpoint trả invalid_client | Kiểm tra client authentication, credential, registration hoặc chứng thư; không retry vô hạn |
| Token endpoint trả invalid_scope hoặc lỗi resource | Kiểm tra scope/audience/resource được đăng ký; không mở rộng quyền tự động |
| Token endpoint timeout hoặc lỗi 5xx | Retry có giới hạn với exponential backoff và jitter; giữ token cũ nếu vẫn còn an toàn |
| Resource server trả 401 với invalid_token | Loại bỏ cache entry tương ứng, lấy token mới và thử lại request tối đa một lần nếu thao tác có thể retry an toàn |
| Resource server trả 403 hoặc insufficient_scope | Token có thể hợp lệ nhưng thiếu quyền; không liên tục làm mới token, cần kiểm tra scope và chính sách |
| Resource server trả lỗi nghiệp vụ hoặc 5xx | Xử lý theo lỗi API; không xóa token chỉ dựa trên lỗi không liên quan đến xác thực |

Nếu server trả 401 invalid_token, client có thể xóa đúng entry cache gắn với request đó, lấy token mới và thử lại một lần. Với thao tác không idempotent, cần có cơ chế idempotency hoặc xác minh request trước khi gửi lại để tránh thực hiện hành động hai lần.

Không tự động refresh khi gặp mọi mã 401/403. Một token mới không sửa được lỗi thiếu scope, sai audience, sai tenant hoặc quyền đối tượng. Lặp lại refresh trong các trường hợp đó chỉ tạo tải và che giấu nguyên nhân thật.

## Bảo vệ token trong cache

Access token dạng Bearer là credential: bất kỳ bên nào sở hữu token đều có thể sử dụng nó trong phạm vi quyền và thời hạn được cấp. Cache vì vậy phải được bảo vệ như kho bí mật.

- Ưu tiên cache trong bộ nhớ của tiến trình nếu không cần chia sẻ token giữa instance.
- Nếu dùng distributed cache, giới hạn quyền đọc/ghi theo workload, mã hóa dữ liệu khi lưu và khi truyền, bật TTL và audit truy cập.
- Không ghi access token vào log, trace, metric label, exception hoặc dashboard.
- Không lưu token trong URL, source control, file cấu hình công khai hoặc image/container layer.
- Tách cache giữa development, staging và production.
- Không chia sẻ token giữa client ID, tenant, audience hoặc scope khác nhau.
- Xóa entry khi credential hoặc client registration bị thu hồi, khi nhận được lỗi invalid_token đáng tin cậy hoặc khi workload bị vô hiệu hóa.
- Với token sender-constrained như DPoP hoặc mTLS, chỉ dùng token trong ngữ cảnh khóa/chứng thư tương ứng; không phân phối token đến instance không sở hữu proof key.

Nếu token cache bị lộ, cần xem đó là sự cố credential. Thu hồi hoặc vô hiệu hóa grant/credential theo khả năng của authorization server, thay credential workload nếu cần và điều tra các lần sử dụng bất thường. Chỉ xóa cache cục bộ không đảm bảo bản sao token bị đánh cắp ở nơi khác đã mất hiệu lực.

## Ví dụ: nhiều instance gọi Inventory API

Một order-service có bốn instance cùng gọi inventory-api. Tất cả instance sử dụng cùng workload identity đã đăng ký và cần scope inventory.read cho audience Inventory API.

1. Mỗi instance xây dựng cache key có issuer, client ID, audience Inventory và scope đã cấp.
2. Khi khởi động, instance đầu tiên chưa có token nên gọi token endpoint bằng Client Credentials.
3. Authorization server trả access token với expires_in=900. Service áp dụng safety margin và lưu token với TTL ngắn hơn 900 giây.
4. Các request tiếp theo đọc lại cache thay vì gọi token endpoint.
5. Khi token gần đến ngưỡng refresh, một instance giành single-flight lock để lấy token mới. Các instance khác chờ hoặc dùng token cũ nếu vẫn còn đủ thời gian.
6. Token mới được lưu nguyên tử. Các request sau đó dùng token mới; token cũ không được dùng sau ngưỡng an toàn.
7. Nếu Inventory API trả 403 insufficient_scope, service kiểm tra quyền đã đăng ký thay vì liên tục lấy token mới.
8. Khi workload credential bị xoay vòng, hệ thống cập nhật cấu hình xác thực và loại bỏ cache entry gắn với phiên bản credential cũ theo kế hoạch chuyển tiếp.

Nếu order-service đồng thời gọi billing-api, nó cần cache key và token riêng cho Billing audience/scope. Không dùng token Inventory cho Billing chỉ vì cùng một service sở hữu cả hai token.

## Checklist triển khai

- [ ] Đọc expires_in từ token response và thống nhất đơn vị thời gian.
- [ ] Tính TTL có safety margin phù hợp với clock skew và độ trễ.
- [ ] Không giả định access token luôn là JWT hoặc tự giải mã để tìm exp.
- [ ] Tạo cache key theo issuer, client/workload, audience/resource, scope và tenant/subject khi áp dụng.
- [ ] Không dùng chung token giữa API hoặc môi trường khác nhau.
- [ ] Làm mới trước hạn với jitter để tránh đồng loạt gọi token endpoint.
- [ ] Dùng single-flight/lock để một cache key chỉ có một lần lấy token đồng thời.
- [ ] Retry có giới hạn, exponential backoff và jitter khi token endpoint gặp lỗi tạm thời.
- [ ] Chỉ xóa entry đúng ngữ cảnh khi gặp 401 invalid_token; không refresh mù quáng khi gặp 403.
- [ ] Bảo vệ cache như kho credential và không ghi token vào log.
- [ ] Với Client Credentials, lấy token mới bằng cách yêu cầu grant lại; không mặc định có refresh token.
- [ ] Có quy trình xóa cache và xử lý sự cố khi credential hoặc workload bị thu hồi.

## Tự kiểm tra

1. expires_in biểu thị thời gian nào và vì sao cache nên có safety margin?
2. Vì sao không nên giả định mọi access token là JWT và tự đọc claim exp ở client?
3. Cache key cần phân biệt những yếu tố nào để tránh dùng nhầm token giữa API hoặc tenant?
4. Refresh-ahead và single-flight giải quyết hai vấn đề gì?
5. Trong Client Credentials Grant, service thường lấy token mới bằng cách nào? Vì sao không nên mặc định có refresh token?
6. Khi resource server trả 401 invalid_token khác gì với 403 insufficient_scope?
7. Vì sao token gắn với DPoP key hoặc chứng thư mTLS không thể được chia sẻ tùy tiện giữa các instance?

Người học nắm vững bài này khi có thể thiết kế cache key đúng ngữ cảnh, tính TTL an toàn từ token response, làm mới trước hạn mà không tạo refresh stampede, phân biệt Client Credentials với Refresh Token Grant và bảo vệ access token như credential trong suốt vòng đời.
