# Audience, thời hạn và chống phát lại client assertion

Khi một OAuth 2.0 client cần chứng minh danh tính với authorization server, nó có thể dùng JWT làm **client assertion**. Với phương thức `private_key_jwt`, client ký assertion bằng khóa riêng đã đăng ký; authorization server xác minh chữ ký bằng khóa công khai tương ứng. Assertion này là bằng chứng xác thực client trong một yêu cầu cụ thể, không phải access token và cũng không phải ID token.

Ba thuộc tính quyết định assertion có thể được chấp nhận là: **audience (`aud`) xác định đúng authorization server**, **thời hạn (`exp`) đủ ngắn**, và **cơ chế chống phát lại** bảo đảm một assertion không thể được sử dụng lặp lại. Nếu thiếu một trong các ràng buộc này, assertion có thể bị gửi nhầm sang máy chủ khác, bị sử dụng sau thời điểm dự kiến hoặc bị kẻ tấn công phát lại để giả mạo client.

Trong module SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC, client authentication là một phần của bảo vệ ranh giới giữa client và authorization server. Nội dung dưới đây áp dụng cho ứng dụng web, mobile, workload và dịch vụ nói chung; không gắn với Java, Spring hay framework cụ thể.

## Client assertion trong OAuth 2.0 là gì?

JWT client assertion là một JWT được client tạo để chứng minh danh tính của chính client với authorization server. Trong `private_key_jwt`, client dùng khóa riêng để ký JWT; khóa riêng phải được bảo vệ ở phía client, còn khóa công khai được đăng ký hoặc liên kết với client tại authorization server.

Client thường gửi assertion đến token endpoint bằng hai tham số:

| Tham số | Giá trị |
| --- | --- |
| `client_assertion_type` | `urn:ietf:params:oauth:client-assertion-type:jwt-bearer` |
| `client_assertion` | JWT assertion đã ký, chứa các claim xác định client, authorization server và thời hạn. |

Ví dụ phần body của token request:

```http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&
scope=inventory.read&
client_id=inventory-worker&
client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&
client_assertion=eyJhbGciOiJSUzI1NiIsImtpZCI6ImNsaWVudC1rZXktMDIifQ...
```

Đây là ví dụ minh họa cho Client Credentials. `private_key_jwt` cũng có thể dùng để xác thực client ở các token request khác nếu authorization server và client đã đăng ký hỗ trợ. Assertion chứng minh client sở hữu khóa riêng tương ứng; quyền được cấp vẫn phụ thuộc grant, scope, resource và policy của authorization server.

JWT client assertion được định nghĩa trong RFC 7523. Khi dùng nó cho client authentication, các claim `iss`, `sub`, `aud` và `exp` có vai trò cốt lõi. `jti` có thể được dùng làm định danh duy nhất để phát hiện assertion bị phát lại.

## Bốn claim cần hiểu rõ

Một payload minh họa:

```json
{
  "iss": "inventory-worker",
  "sub": "inventory-worker",
  "aud": "https://id.example.com/token",
  "iat": 1796385000,
  "exp": 1796385060,
  "jti": "7f3b0f9a-7b64-4e9d-9b2e-41f1a7c6d230"
}
```

Các giá trị chỉ mang tính minh họa. Ý nghĩa của chúng:

| Claim | Ý nghĩa trong client assertion | Kiểm tra phía authorization server |
| --- | --- | --- |
| `iss` | Issuer của assertion. Với JWT dùng để xác thực client theo RFC 7523, giá trị là `client_id` của client. | Phải khớp client đã đăng ký và client được xác định trong request. |
| `sub` | Subject mà assertion đại diện. Với client authentication, giá trị cũng là `client_id`. | Phải khớp client được xác thực; không chấp nhận subject là một người dùng hoặc client khác. |
| `aud` | Audience nhận assertion, tức authorization server dự kiến xử lý nó. | Phải xác định đúng authorization server; thường là token endpoint URL theo cấu hình của provider. |
| `exp` | Thời điểm assertion hết hạn, tính bằng Unix time. | Phải còn hiệu lực tại thời điểm xác minh; assertion quá hạn phải bị từ chối. |
| `jti` | Định danh duy nhất của assertion. | Nếu server áp dụng replay detection, phải từ chối `jti` đã được sử dụng trong phạm vi kiểm tra. |
| `iat` | Thời điểm assertion được tạo. | Có thể dùng để kiểm tra độ mới và phát hiện thời gian bất thường; cần quy định clock skew. |
| `nbf` | Thời điểm assertion bắt đầu có hiệu lực nếu được dùng. | Không chấp nhận trước thời điểm này, có xét clock skew nhỏ theo policy. |

`iss` và `sub` thường cùng là `client_id` trong JWT client authentication theo RFC 7523. Không nhầm hai claim này với subject người dùng trong ID token. Client assertion xác thực ứng dụng/workload; nó không chứng minh một người dùng cụ thể đã đăng nhập.

## Audience phải xác định đúng authorization server

`aud` giới hạn nơi assertion được phép sử dụng. Với client assertion, audience phải nhận diện authorization server là bên dự kiến xử lý assertion. Trong nhiều triển khai, giá trị được cấu hình là URL của token endpoint, ví dụ `https://id.example.com/token`. Một số provider có quy ước audience khác được tài liệu hóa, chẳng hạn định danh issuer hoặc authorization server. Client phải dùng đúng giá trị đã đăng ký/thỏa thuận; không tự suy đoán hoặc thay đổi tùy tiện.

Audience giúp ngăn assertion bị dùng nhầm ở một authorization server khác. Giả sử client ký assertion dành cho `https://id.example.com/token`, nhưng kẻ tấn công chuyển assertion đó đến `https://login.attacker.example/token`. Authorization server thứ hai phải từ chối vì audience không khớp với chính nó, kể cả khi JWT có chữ ký hợp lệ.

Phân biệt audience của client assertion với audience của access token:

| Credential | `aud` hướng đến ai? | Mục đích |
| --- | --- | --- |
| JWT client assertion | Authorization server/token endpoint | Xác thực client tại token endpoint. |
| Access token | Resource server/API | Cho phép client truy cập API theo grant được cấp. |
| ID token | OIDC client (`client_id`) | Truyền kết quả xác thực danh tính cho client. |

Không đặt audience của API vào client assertion chỉ vì token request đang xin scope cho API đó. Client assertion được gửi đến authorization server; access token sau khi phát hành mới được ràng buộc với resource server theo cơ chế audience/resource của hệ thống.

Authorization server cần so sánh audience với danh sách giá trị được phép cho đúng issuer, tenant và endpoint. Không dùng kiểm tra chuỗi con như `aud.includes("example.com")`, không bỏ qua scheme/host/path và không chấp nhận một audience rộng chung chung nếu nó làm assertion có thể dùng ở nhiều server ngoài dự kiến.

## Thời hạn `exp` và độ mới của assertion

`exp` là thời điểm assertion không còn được chấp nhận. JWT client assertion cần có thời hạn và authorization server phải từ chối assertion đã hết hạn. Thời gian sống nên ngắn, đủ để hoàn tất một request token thông thường. RFC không ấn định một TTL duy nhất phù hợp cho mọi hệ thống; provider có thể đặt giới hạn tối đa và client phải tuân theo giới hạn đó.

Ví dụ assertion sống trong khoảng 60 giây:

```json
{
  "iat": 1796385000,
  "exp": 1796385060
}
```

Đây chỉ là ví dụ về khoảng thời gian, không phải giá trị mặc định bắt buộc. Hệ thống có thể dùng thời hạn ngắn hơn tùy độ trễ mạng và đồng bộ đồng hồ. Không đặt TTL dài hàng giờ chỉ để tránh phải tạo assertion mới cho mỗi request; assertion là credential xác thực client và nên có cửa sổ sử dụng ngắn.

`iat` cho biết thời điểm tạo và có thể được dùng để từ chối assertion có thời gian phát hành quá xa hoặc nằm trong tương lai vượt ngưỡng cho phép. `nbf` nếu có xác định thời điểm bắt đầu hiệu lực. Các kiểm tra này cần thống nhất với chính sách clock skew giữa client và authorization server.

### Clock skew và đồng bộ thời gian

Client và authorization server có thể lệch đồng hồ vài giây. Nếu kiểm tra thời gian quá cứng, request hợp lệ có thể bị từ chối; nếu nới quá rộng, cửa sổ sử dụng assertion bị kéo dài.

Các nguyên tắc vận hành:

- Đồng bộ thời gian máy chủ bằng nguồn thời gian đáng tin cậy.
- Chỉ cho phép clock skew nhỏ, có giới hạn rõ và được cấu hình nhất quán.
- Không dùng clock skew để bù cho TTL dài hoặc đồng hồ hệ thống sai nghiêm trọng.
- Kiểm tra `exp` ở phía server; không dựa vào đồng hồ client để quyết định assertion còn hợp lệ.
- Ghi nhận lỗi lệch thời gian bằng mã lỗi/correlation ID, không ghi toàn bộ assertion.

## Chống phát lại bằng `jti`

Chữ ký hợp lệ không ngăn một JWT bị gửi lại. Nếu kẻ tấn công lấy được client assertion trước khi nó hết hạn, họ có thể thử gửi lại assertion đến token endpoint. `jti` cung cấp một định danh duy nhất để authorization server phát hiện cùng assertion đã xuất hiện trước đó.

Để replay detection có hiệu lực, chỉ thêm claim `jti` vào JWT là chưa đủ. Authorization server phải lưu hoặc theo dõi các `jti` đã sử dụng và từ chối lần xuất hiện tiếp theo trong thời hạn assertion có thể được chấp nhận.

Một quy trình điển hình:

1. Client tạo `jti` mới, khó đoán và duy nhất cho assertion hiện tại.
2. Client ký JWT, đặt `exp` ngắn và `aud` đúng authorization server.
3. Authorization server xác minh chữ ký, issuer, subject, audience và thời hạn.
4. Server kiểm tra `jti` trong phạm vi client/issuer tương ứng.
5. Server thực hiện thao tác ghi nhận `jti` chưa từng dùng theo cách nguyên tử. Nếu `jti` đã tồn tại, từ chối assertion.
6. Server tiếp tục xác thực client và xử lý token request theo grant/policy.
7. Bản ghi replay được giữ ít nhất đến khi assertion chắc chắn hết thời hạn chấp nhận, bao gồm phần clock skew được cấu hình.

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant AS as Authorization server
    participant R as Replay store
    C->>C: Tạo JWT với iss, sub, aud, exp, jti
    C->>AS: Token request kèm client_assertion
    AS->>AS: Xác minh chữ ký và thuật toán
    AS->>AS: Kiểm tra iss, sub, aud, exp
    AS->>R: Consume (client_id, jti) một lần
    alt jti đã tồn tại
        R-->>AS: Replay detected
        AS-->>C: Từ chối client authentication
    else jti mới
        R-->>AS: Đã ghi nhận thành công
        AS->>AS: Xử lý grant và policy
        AS-->>C: Token response hoặc lỗi grant
    end
```

`jti` cần duy nhất trong phạm vi mà authorization server kiểm tra. Một khóa tra cứu thực tế có thể kết hợp issuer/client ID với `jti`, ví dụ `(client_id, jti)`, để tránh va chạm giữa các client độc lập. Cách định danh và lưu trữ cụ thể phụ thuộc kiến trúc, nhưng kiểm tra và ghi nhận phải là một thao tác nguyên tử.

## Vì sao replay store phải nguyên tử và dùng chung?

Giả sử hai request giống hệt nhau đến hai instance authorization server gần như đồng thời. Nếu mỗi instance thực hiện hai bước riêng biệt “kiểm tra `jti` chưa có” rồi “ghi `jti`”, cả hai có thể cùng đọc trạng thái chưa tồn tại và cùng chấp nhận assertion. Đây là race condition.

Replay store cần hỗ trợ thao tác consume-if-absent hoặc ràng buộc duy nhất tương đương. Chỉ một request được phép tạo bản ghi; request cạnh tranh phải nhận kết quả đã tồn tại và bị từ chối. Trong hệ thống nhiều instance hoặc nhiều vùng, kho replay phải được chia sẻ hoặc đồng bộ theo cách bảo đảm tính nhất quán cần thiết cho replay detection.

Một số lựa chọn triển khai:

- Kho dữ liệu có unique constraint trên khóa `(client_id, jti)` và thao tác insert nguyên tử.
- Cache phân tán hỗ trợ lệnh ghi nếu chưa tồn tại (set-if-absent) cùng TTL.
- Replay service dùng API consume một lần và đảm bảo đồng nhất giữa các node.

TTL của bản ghi nên kéo dài đến sau `exp` cộng clock skew tối đa mà server chấp nhận. Nếu xóa bản ghi quá sớm, assertion vẫn còn hiệu lực có thể được phát lại. Nếu lưu quá lâu, kho replay phình to; cần TTL và giới hạn tốc độ hợp lý. Không cần lưu nguyên JWT; lưu định danh `jti`, client và thời điểm hết hạn thường đủ cho mục tiêu này.

## Mỗi request cần assertion mới

Client nên tạo assertion mới cho từng lần xác thực client, với `jti` mới và thời hạn ngắn. Không cache rồi tái sử dụng một assertion cho nhiều token request. Nếu server đã ghi nhận `jti`, lần sử dụng kế tiếp phải bị coi là replay.

Khi request bị timeout, client không thể luôn biết authorization server đã nhận và xử lý assertion hay chưa. Nếu retry cùng assertion, request mới có thể bị từ chối vì replay; đó là hành vi bảo vệ dự kiến. Client cần tạo assertion mới cho lần thử mới, nhưng vẫn phải xử lý cẩn thận trạng thái của grant/request trước đó. Ví dụ, nếu request đang đổi authorization code, không được suy ra rằng chỉ cần tạo assertion mới rồi gửi lại code cũ là an toàn; authorization code cũng có quy tắc dùng một lần riêng.

Không dùng lại `jti` khi tạo assertion mới, kể cả khi các claim khác giống nhau. Nếu cần correlation giữa các lần thử, dùng request ID nội bộ riêng, không tái sử dụng định danh chống replay.

## Quy trình xác minh phía authorization server

Authorization server cần xác minh client assertion theo đúng thứ tự và ngữ cảnh client registration. Một quy trình tham khảo:

1. Xác định client từ token request và tìm cấu hình client đã đăng ký.
2. Chỉ chấp nhận phương thức client authentication đã đăng ký, ví dụ `private_key_jwt`.
3. Phân tích JWT nghiêm ngặt; giới hạn kích thước và cấu trúc header/payload.
4. Chỉ cho phép thuật toán chữ ký đã cấu hình cho client; từ chối `alg=none` và thuật toán không được phép.
5. Chọn public key thuộc đúng client từ đăng ký/JWKS đã tin cậy; kiểm tra `kid`, loại khóa và mục đích sử dụng.
6. Xác minh chữ ký trước khi tin các claim.
7. Kiểm tra `iss` và `sub` đều khớp `client_id` theo profile JWT client authentication.
8. Kiểm tra `aud` đúng authorization server/token endpoint đang xử lý request.
9. Kiểm tra `exp`, `iat` và `nbf` nếu có, với clock skew nhỏ đã cấu hình.
10. Kiểm tra `jti` và consume một lần bằng thao tác nguyên tử nếu replay detection được áp dụng.
11. Xác nhận khóa ký vẫn đang hoạt động, chưa bị thu hồi và thuộc client đang xác thực.
12. Chỉ sau khi client authentication thành công mới xử lý grant, scope, resource và policy cấp token.

Thứ tự chi tiết có thể được tối ưu để giảm tải, nhưng không được dùng claim chưa xác minh để cấp quyền hoặc chọn khóa từ nguồn không tin cậy. Không phát hành access token nếu client assertion không vượt qua toàn bộ kiểm tra bắt buộc.

## Chọn khóa, `kid` và xoay vòng khóa

Với `private_key_jwt`, client ký assertion bằng private key; authorization server dùng public key đã đăng ký để xác minh. `kid` trong JWT header giúp chọn đúng khóa khi client có nhiều khóa hoạt động hoặc đang xoay vòng.

Các nguyên tắc quản lý khóa:

- Private key chỉ nằm trong môi trường được bảo vệ, chẳng hạn HSM, KMS hoặc secret store có kiểm soát truy cập.
- Không nhúng private key vào source code, image container, file cấu hình công khai hoặc log.
- Public key phải được liên kết với đúng `client_id` thông qua quy trình đăng ký và xác minh.
- `kid` chỉ là gợi ý chọn khóa trong tập khóa đã tin cậy; không tải public key từ URL tùy ý do JWT header cung cấp.
- Dùng thuật toán chữ ký mạnh và allowlist rõ ràng theo cấu hình client.
- Khi xoay vòng, công bố khóa mới trước khi sử dụng nếu quy trình provider yêu cầu; duy trì khóa cũ trong giai đoạn chuyển tiếp có kiểm soát.
- Khi nghi private key bị lộ, thu hồi khóa công khai tương ứng trong client registration, ngừng phát hành assertion bằng khóa đó và điều tra các lần xác thực gần đây.

Một assertion có chữ ký hợp lệ vẫn phải vượt qua `aud`, `exp`, `jti` và các claim khác. Khóa đúng không thể bù cho audience sai hoặc assertion bị phát lại.

## Các tình huống tấn công và cách phòng vệ

| Tình huống | Hậu quả | Kiểm soát chính |
| --- | --- | --- |
| Assertion bị chuyển đến authorization server khác | Client bị mạo danh ở server không phải đích dự kiến nếu server chấp nhận sai audience. | Kiểm tra `aud` chính xác theo authorization server đã cấu hình. |
| Assertion bị giữ lại rồi phát lại | Một request xác thực client có thể bị gửi lại trong cửa sổ hiệu lực. | `jti` duy nhất, replay store nguyên tử, TTL ngắn và TLS. |
| Assertion hết hạn nhưng vẫn được chấp nhận | Credential cũ tiếp tục có thể được dùng. | Kiểm tra `exp` nghiêm ngặt, clock skew nhỏ và đồng bộ thời gian. |
| `jti` được tạo theo bộ đếm dễ đoán hoặc tái sử dụng | Khó phát hiện replay hoặc tạo va chạm định danh. | CSPRNG/UUID đủ mạnh và assertion mới cho từng request. |
| Hai instance cùng chấp nhận một `jti` | Replay detection bị vượt qua do race condition. | Consume-if-absent/unique constraint và replay store dùng chung. |
| Chọn khóa từ `jku` không tin cậy | Kẻ tấn công có thể khiến server xác minh bằng khóa của chính họ. | Chỉ dùng khóa gắn với client registration hoặc JWKS đã tin cậy. |
| Thuật toán bị hạ cấp hoặc nhầm lẫn | Chữ ký yếu hoặc không được kiểm tra có thể bị chấp nhận. | Allowlist thuật toán và kiểm tra loại/mục đích khóa. |
| Private key bị lộ | Kẻ tấn công có thể ký assertion mới như client thật. | HSM/KMS, phân quyền, rotation, revoke và giám sát bất thường. |

## Xử lý lỗi và phản hồi

Nếu assertion không hợp lệ, authorization server thường từ chối xác thực client, ví dụ trả `invalid_client` theo ngữ cảnh token endpoint. Không nên tiết lộ quá nhiều chi tiết cho bên gọi nếu điều đó giúp dò cấu hình, khóa hoặc trạng thái replay.

Client nên phân biệt lỗi cấu hình với lỗi tạm thời:

- **Audience sai:** kiểm tra issuer/token endpoint và cấu hình provider; không thử lần lượt các audience tùy ý.
- **Assertion hết hạn:** tạo assertion mới với thời gian hợp lệ; kiểm tra đồng hồ hệ thống nếu lỗi xảy ra liên tục.
- **Replay bị phát hiện:** tạo assertion mới cho request mới; điều tra xem có retry tự động, callback trùng hoặc credential bị lộ không.
- **Chữ ký sai hoặc `kid` không được nhận diện:** kiểm tra key registration và trạng thái rotation; không tắt xác minh chữ ký để khắc phục tạm thời.
- **Replay store không khả dụng:** nếu không thể bảo đảm kiểm tra chống replay theo policy, từ chối xác thực hoặc trả lỗi tạm thời; không tự động bỏ qua kiểm tra.

Log vận hành nên ghi client ID, issuer alias, thời điểm, loại lỗi, `kid` và correlation ID nếu các trường này không nhạy cảm. Không ghi nguyên client assertion, private key, token hoặc thông tin xác thực vào log.

## Áp dụng cho web, mobile và workload

`private_key_jwt` phù hợp nhất khi client có thể bảo vệ private key. Cách bảo vệ khóa khác nhau theo loại client:

| Loại client | Cách áp dụng | Điểm cần chú ý |
| --- | --- | --- |
| Web backend/confidential client | Backend ký assertion bằng khóa được quản lý qua KMS/HSM hoặc secret store. | Không gửi private key xuống trình duyệt; tạo assertion mới cho mỗi token request. |
| SPA chạy trong trình duyệt | Thường không thể bảo vệ private key dùng chung như một confidential client. | Không nhúng private key hoặc client secret vào JavaScript; dùng mô hình public client với PKCE theo cấu hình provider. |
| Mobile native | Khóa thiết bị có thể được bảo vệ bằng kho khóa hệ điều hành, nhưng ứng dụng vẫn là public client theo mô hình OAuth thông thường. | Không coi khóa nhúng trong binary là bí mật; chọn phương thức phù hợp với threat model và hướng dẫn provider. |
| Service-to-service/workload | Workload có thể dùng private key riêng, khóa ngắn hạn hoặc danh tính workload được quản lý. | Cô lập khóa theo workload, giới hạn audience, TTL và scope; giám sát replay và rotation. |

Không nên áp đặt `private_key_jwt` lên mọi loại ứng dụng. Public client không có nơi lưu bí mật dùng chung an toàn; PKCE bảo vệ authorization code, còn cơ chế client authentication phải được lựa chọn theo khả năng và profile của client. Với workload, danh tính máy và khóa ký cần được quản trị như credential có giá trị cao.

## Ví dụ tổng hợp: dịch vụ đồng bộ kho hàng

Một workload `inventory-worker` gọi token endpoint để lấy access token cho API kho hàng. Client được đăng ký `private_key_jwt` và có public key `client-key-02` trong cấu hình của authorization server.

1. Workload tạo JWT mới với `iss` và `sub` bằng `inventory-worker`, `aud` là token endpoint đã cấu hình, `exp` ngắn và `jti` mới.
2. Workload ký JWT bằng private key được bảo vệ trong KMS.
3. Workload gửi token request kèm `client_assertion_type` và `client_assertion`.
4. Authorization server tìm client registration, chọn public key theo `kid`, xác minh chữ ký và kiểm tra `iss`, `sub`, `aud`, `exp`.
5. Server consume `(client_id, jti)` trong replay store. Nếu `jti` đã dùng, request bị từ chối; nếu mới, server tiếp tục kiểm tra grant và scope `inventory.read`.
6. Khi hợp lệ, server phát hành access token cho API kho hàng. API xác minh token theo audience và policy của chính nó.
7. Ở lần token request tiếp theo, workload tạo assertion mới với `jti` mới; không tái sử dụng assertion cũ.

```mermaid
sequenceDiagram
    participant W as Inventory worker
    participant K as KMS / Key store
    participant AS as Authorization server
    participant RS as Replay store
    participant API as Inventory API
    W->>W: Tạo claims iss, sub, aud, exp, jti
    W->>K: Yêu cầu ký JWT
    K-->>W: JWT client assertion đã ký
    W->>AS: POST /token với client_assertion
    AS->>AS: Xác minh chữ ký và client registration
    AS->>AS: Kiểm tra audience và thời hạn
    AS->>RS: Consume client_id + jti
    RS-->>AS: Assertion mới hoặc đã bị replay
    AS-->>W: Access token hoặc lỗi xác thực client
    W->>API: Gọi API bằng access token
    API->>API: Xác minh access token và policy tài nguyên
    API-->>W: Kết quả được phép
```

Nếu workload gửi lại cùng assertion vì retry HTTP tự động, replay store sẽ từ chối lần thứ hai. Vì vậy cần tắt retry mù quáng cho token request hoặc cấu hình retry để tạo assertion mới, đồng thời xử lý riêng tính dùng một lần của authorization code/grant nếu request đang đổi code.

## Bảng kiểm triển khai

| Nhóm | Câu hỏi cần xác nhận |
| --- | --- |
| Client registration | Client đã đăng ký `private_key_jwt` và public key tương ứng chưa? |
| Issuer/subject | `iss` và `sub` có khớp chính xác `client_id` theo RFC 7523 không? |
| Audience | `aud` có xác định đúng authorization server/token endpoint theo tài liệu provider không? |
| Thời hạn | `exp` có bắt buộc, ngắn và nằm trong giới hạn server chấp nhận không? |
| Thời gian | Hệ thống có đồng bộ clock và giới hạn clock skew nhỏ không? |
| Replay | `jti` có mới cho mỗi assertion và được consume nguyên tử không? |
| Lưu replay | Replay store có dùng chung giữa các instance và giữ bản ghi đến sau `exp` cộng skew không? |
| Chữ ký | Thuật toán có allowlist, khóa có gắn đúng client và `kid` có được xử lý an toàn không? |
| Rotation | Có quy trình công bố, chuyển tiếp và thu hồi khóa khi nghi lộ không? |
| Retry | Client, proxy và service mesh có tránh gửi lại cùng assertion không? |
| Logging | Log có loại bỏ assertion, private key, token và dữ liệu xác thực không? |
| Resource API | Access token sau khi phát hành có audience và scope đúng API đích không? |

## Những lỗi triển khai thường gặp

- **Dùng audience của API cho client assertion.** Assertion gửi đến authorization server; audience cần xác định server xử lý assertion, không phải resource server sẽ nhận access token.
- **Dùng `aud` quá rộng.** Giá trị chung chung làm assertion có thể được chấp nhận ngoài đích dự kiến. Dùng audience chính xác theo cấu hình provider.
- **Đặt `exp` quá xa.** Assertion bị lộ có cửa sổ sử dụng dài. Giữ TTL ngắn và tuân theo giới hạn authorization server.
- **Chỉ thêm `jti` nhưng không lưu trạng thái đã dùng.** Claim không tự chống replay; server phải ghi nhận và từ chối `jti` trùng.
- **Kiểm tra rồi ghi `jti` bằng hai thao tác riêng.** Hai request đồng thời có thể cùng được chấp nhận. Dùng thao tác consume nguyên tử.
- **Replay store chỉ nằm trong bộ nhớ từng instance.** Request có thể đến node khác và không phát hiện replay. Dùng kho chia sẻ hoặc cơ chế nhất quán phù hợp.
- **Tái sử dụng assertion cho nhiều request.** Mỗi lần xác thực client cần assertion mới với `jti` mới.
- **Tin `kid` hoặc URL khóa do token cung cấp.** Chỉ dùng public key đã gắn với client registration/JWKS tin cậy.
- **Bỏ qua xác minh khi replay store hoặc JWKS gặp lỗi.** Nếu không thể xác minh theo policy, từ chối hoặc trả lỗi tạm thời; không fail open.
- **Đưa private key vào ứng dụng public.** Không nhúng khóa bí mật vào SPA hoặc binary mobile và coi đó là confidential client.

Client assertion chỉ an toàn khi được ràng buộc với đúng authorization server, có thời hạn ngắn và được bảo vệ trước replay. `aud` giới hạn nơi assertion được dùng; `exp` giới hạn thời gian; `jti` kết hợp replay store nguyên tử giúp bảo đảm assertion chỉ được tiêu thụ một lần trong cửa sổ hiệu lực. Khi phối hợp các kiểm tra này với chữ ký, khóa client được quản lý an toàn và policy cấp quyền, authorization server có thể xác thực workload đáng tin cậy trước khi phát hành token.
