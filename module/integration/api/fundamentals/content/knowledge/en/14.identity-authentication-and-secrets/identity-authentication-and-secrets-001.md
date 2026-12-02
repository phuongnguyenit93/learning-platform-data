# Phân biệt nhận diện, xác thực, phân quyền và kiểm toán

Một hệ thống bán hàng gọi API kho để xác nhận bản giữ hàng `res_8472`. Request mang `userId: "u_102"` và một access token. API biết tên người dùng, kiểm tra token thành công, rồi trả `200 OK`. Liệu như vậy đã đủ an toàn? **Chưa chắc**: bản giữ hàng có thể thuộc khách hàng khác, người dùng chỉ có quyền xem chứ không được xác nhận, hoặc hệ thống không ghi nhận được ai đã thực hiện thay đổi để điều tra về sau.

Bốn công việc thường bị gọi chung là “kiểm tra quyền” thực chất có mục đích khác nhau:

1. **Nhận diện** (*identification*): chủ thể đang **tự nhận hoặc được gắn với danh tính nào**?
2. **Xác thực** (*authentication*): có đủ **bằng chứng đáng tin** rằng chủ thể đang sử dụng danh tính ấy không?
3. **Phân quyền** (*authorization*): chủ thể đã được xác thực có **được phép làm hành động cụ thể trên tài nguyên cụ thể trong ngữ cảnh hiện tại** không?
4. **Kiểm toán** (*auditing*): có thể **truy vết, đối chiếu và kiểm tra** điều gì đã xảy ra, do ai hoặc hệ thống nào thực hiện, vào lúc nào và với kết quả gì?

Bài thuộc chương **Danh tính, xác thực và thông tin bí mật** của module **INTEGRATION_API_FUNDAMENTALS**. Mục tiêu của module là xây nền tảng thiết kế API như **hợp đồng giao tiếp giữa các hệ thống**, bao gồm request–response, dữ liệu trao đổi và HTTP, xử lý lỗi, bảo mật, độ tin cậy, hiệu năng và tương thích. Vì vậy ta sẽ xem bốn khái niệm **qua hành vi API mà provider và consumer phải thống nhất**, chứ không chỉ qua định nghĩa lý thuyết.

Ví dụ xuyên suốt sử dụng `https://api.warehouse.example/v1/reservations` với hai tenant giả định `tenant-A`, `tenant-B`. Mọi ID, endpoint, quyền, token placeholder và chính sách là **minh họa**, không phải một hệ thống đang tồn tại.

## 1. Một request, bốn câu hỏi độc lập

Giả sử API nhận:

```http
POST /v1/reservations/res_8472/confirm HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: confirm-res_8472-1042

{"confirmedBy":"u_102"}
```

Để xử lý đúng, server không chỉ đọc `confirmedBy` rồi thực hiện nghiệp vụ. Nó phải xác định:

| Tầng | Câu hỏi chính | Bằng chứng/đầu vào cần xem xét | Quyết định hoặc đầu ra |
| --- | --- | --- | --- |
| **Nhận diện** | Request đang đại diện cho **ai/cái gì**? | Subject/principal, client ID, tenant, claims từ nguồn đã tin cậy | Danh tính ứng viên để kiểm tra |
| **Xác thực** | Danh tính ấy có được **chứng minh** theo cơ chế hỗ trợ? | Token hợp lệ, session, chứng thư TLS, chữ ký hoặc credential được quản lý | Chấp nhận/từ chối danh tính đã xác thực |
| **Phân quyền** | Chủ thể này **được xác nhận `res_8472`** ở thời điểm này chứ? | Vai trò/quyền, quan hệ sở hữu, tenant, trạng thái tài nguyên, chính sách | Permit/deny theo hành động và tài nguyên |
| **Kiểm toán** | Có thể **chứng minh và giải thích kết quả** của lần yêu cầu này? | Actor đã xác thực, hành động, tài nguyên, outcome, thời gian, correlation ID | Audit event/trace được bảo vệ và tra cứu theo quyền |

**Trả lời được một câu hỏi không thay thế ba câu còn lại.** Nhận diện `u_102` không chứng minh người gọi là `u_102`; xác thực đúng không chứng minh được quyền sửa tài nguyên; một thao tác được cấp quyền không tự tạo bằng chứng kiểm toán; bản ghi log cũng không thể biến một thao tác trái phép thành hợp lệ.

### 1.1. Mô hình bốn câu hỏi

```mermaid
flowchart TD
    A["HTTP request<br/>được gửi tới API"]
    I["1. Nhận diện<br/>Danh tính được khai báo / ánh xạ"]
    AU{"2. Xác thực<br/>Bằng chứng danh tính hợp lệ?"}
    U["401 hoặc lỗi xác thực phù hợp"]
    Z{"3. Phân quyền<br/>Actor + action + resource + context?"}
    D["403 / 404 theo chính sách<br/>Không thực hiện thao tác"]
    B["Thực hiện thao tác nghiệp vụ<br/>với kiểm soát đồng thời"]
    L["4. Ghi nhận sự kiện kiểm toán<br/>actor, action, outcome, context"]
    R["Trả HTTP response<br/>theo hợp đồng"]
    A --> I --> AU
    AU -->|"Không"| U --> L
    AU -->|"Có"| Z
    Z -->|"Deny"| D --> L
    Z -->|"Permit"| B --> L
    L --> R
```

Sơ đồ là **luồng tư duy**, không phải yêu cầu mọi hệ thống phải chờ ghi log trước khi trả response. Trong triển khai thực tế, audit có thể diễn ra theo các bước an toàn khác nhau; với sự kiện quan trọng phải bảo đảm **không làm mất bằng chứng khi thao tác nghiệp vụ đã commit**. Mức bảo đảm, chính sách khi kho audit không sẵn sàng và ranh giới transaction cần được quy định rõ.

## 2. Nhận diện: tên, mã định danh và lời khai về chủ thể

**Nhận diện** là việc xác định hoặc trình bày **danh tính ứng viên** của chủ thể. Danh tính có thể đại diện cho người dùng, ứng dụng, workload, tổ chức hoặc một thiết bị. Ví dụ:

- `userId = "u_102"`: định danh logic của người dùng.
- `client_id = "sales-service"`: định danh một ứng dụng tham gia giao tiếp.
- `tenantId = "tenant-A"`: phạm vi tổ chức trong hệ thống đa tenant.
- `serviceAccount = "warehouse-sync"`: danh tính của một tiến trình.
- `email = "agent@example.test"`: thuộc tính liên hệ, có thể **không phải** định danh ổn định.

Một request **có thể tự khai** danh tính:

```http
POST /v1/reservations/res_8472/confirm HTTP/1.1
Host: api.warehouse.example
X-User-Id: admin
X-Tenant-Id: tenant-A
```

Hai header trên **không tự chứng minh** caller là admin hoặc thuộc tenant A. Bất kỳ client nào có quyền gửi request đến endpoint cũng có thể cố đặt những chuỗi ấy, trừ khi server có ranh giới tin cậy được bảo vệ.

### 2.1. Định danh không phải bí mật

| Giá trị | Công dụng chính | Có tự chứng minh danh tính không? |
| --- | --- | --- |
| Username, email, `userId` | Nhận diện tài khoản hoặc tìm kiếm hồ sơ | **Không** |
| `client_id` | Nhận diện ứng dụng với authorization server hoặc API | **Không**, nếu chỉ là định danh công khai |
| `tenantId` | Xác định vùng dữ liệu/tổ chức | **Không** |
| `X-Request-Id` | Tương quan request và log | **Không** |
| API key bí mật được phát hành và xác minh | Có thể vừa nhận diện client vừa **xác thực** bằng việc chứng minh sở hữu secret | **Có điều kiện**, phụ thuộc cơ chế và bảo vệ khóa |
| Access token hợp lệ được API xác minh | Có thể chứa danh tính/scope và chứng minh khả năng sử dụng token | **Có điều kiện**, phụ thuộc token, issuer, audience, thời hạn và chính sách |

Không được xem ID khó đoán là cơ chế phân quyền. Ngay cả khi `res_8472` hoặc UUID không dễ đoán, API vẫn cần kiểm tra **caller có quyền đối với đúng tài nguyên ấy**. ID khó đoán là một thuộc tính hỗ trợ giảm đoán mò, không thay thế authorization.

### 2.2. Định danh ổn định khác thuộc tính có thể thay đổi

Email, tên hiển thị hoặc số điện thoại có thể được đổi hoặc tái sử dụng. Một hệ thống cần khóa danh tính dài hạn thường dùng **subject identifier** ổn định trong phạm vi issuer/tenant đã định, ví dụ cặp `(issuer, subject)`. Không nên mặc nhiên cho rằng hai hệ thống có cùng `userId = 102` thì nói về cùng một người.

Nếu API hỗ trợ nhiều identity provider, cần có quy tắc **liên kết danh tính** có kiểm soát. Việc hai tài khoản chia sẻ email chưa chứng minh chúng là một chủ thể, cũng không nên tự động hợp nhất tài khoản chỉ vì một email do client tự khai.

### 2.3. Identity proofing khác authentication mỗi lần đăng nhập

**Identity proofing** là quá trình xác minh thông tin ban đầu về một cá nhân hoặc tổ chức khi đăng ký/cấp danh tính, ở mức bảo đảm phù hợp. **Authentication** là việc xác minh một bên đang chứng minh quyền sử dụng danh tính/credential trong một phiên hoặc request.

Một user có thể xác thực thành công bằng mật khẩu nhưng hồ sơ gốc chưa trải qua quy trình kiểm tra danh tính thực ngoài đời. Ngược lại, tài khoản từng được xác minh rất kỹ vẫn có thể bị đánh cắp credential. Hai loại bảo đảm này cần được tách trong hệ thống có yêu cầu cao.

## 3. Xác thực: kiểm chứng bằng chứng, không tin lời khai

**Xác thực** (*authentication, authn*) là việc bên nhận yêu cầu xác minh credential hoặc cơ chế chứng minh theo chính sách, rồi thiết lập một **principal đáng tin cậy** để các bước tiếp theo sử dụng.

Một số cơ chế phổ biến trong tích hợp API:

| Cơ chế | Bằng chứng chính | Trường hợp dùng | Giới hạn cần hiểu |
| --- | --- | --- | --- |
| Tài khoản + mật khẩu trong luồng đăng nhập | Bí mật mà người dùng biết, có thể thêm MFA | Thiết lập session/token cho người dùng | Không nên gửi mật khẩu tới mọi API nghiệp vụ; chống credential stuffing và lưu hash đúng chuẩn |
| Session cookie được server quản lý | Session identifier gắn với phiên hợp lệ | Ứng dụng web, BFF | Cần cookie bảo vệ, CSRF defense theo bối cảnh, hạn phiên và logout |
| OAuth 2.x bearer access token | Khả năng trình token hợp lệ | API client dùng delegated hoặc machine access | Ai lấy được bearer token có thể dùng trong phạm vi token; cần kiểm tra issuer/audience/scope/time |
| API key bí mật | Khóa được phát hành cho caller, gửi qua kênh được bảo vệ | Tích hợp dịch vụ tương đối đơn giản | Khóa dễ bị lộ khi log/config; thường nhận diện ứng dụng chứ không đại diện từng người |
| Mutual TLS (*mTLS*) | Chứng thư và quyền sở hữu private key của đầu kết nối | Service-to-service, môi trường quản lý danh tính workload | Chứng minh bên TLS, **không tự** cấp quyền mọi tài nguyên |
| Request signing hoặc proof-of-possession token | Chữ ký/khả năng sở hữu khóa theo giao thức | Yêu cầu giảm rủi ro replay hoặc binding người gọi | Cần chuẩn hóa thời gian, nonce, canonicalization, key rotation và phạm vi ký |

**Authentication không chỉ là kiểm tra chuỗi có đúng format.** Parser đọc được JWT không chứng minh token hợp lệ; header `Authorization` có mặt không chứng minh caller có quyền; kết nối HTTPS mã hóa đường truyền không tự xác thực người dùng cuối của nghiệp vụ.

### 3.1. Bearer token trong HTTP

Ví dụ gọi API:

```http
GET /v1/reservations/res_8472 HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <access-token>
Accept: application/json
```

`Bearer` là một **HTTP authentication scheme**. Với bearer token, phía sở hữu token có thể dùng nó nếu API chấp nhận; do đó:

- Chỉ truyền token qua **TLS được xác minh đúng**, không qua URL/query string để tránh lộ lịch sử/log.
- Không ghi giá trị token vào application log, trace, analytics hoặc response lỗi.
- Giới hạn thời hạn, audience và scope theo nhu cầu; thu hồi/rotation theo hệ thống phát hành.
- Xác định token được phát cho **client nào**, **chủ thể nào** và **API nào**, không lấy một chuỗi `sub` chưa được xác thực làm căn cứ.

### 3.2. Nếu access token là JWT

JWT là **định dạng token**, không tự đồng nghĩa “an toàn” hay “được phép”. Ví dụ payload **minh họa, không có chữ ký hợp lệ**:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user-102",
  "aud": "warehouse-api",
  "exp": 1795773600,
  "iat": 1795770000,
  "scope": "reservations:read reservations:confirm",
  "tenant_id": "tenant-A"
}
```

Phía resource server phải thực hiện validation theo **trust configuration**:

1. Chấp nhận **thuật toán ký** đã cấu hình, không lấy thuật toán tùy ý từ token để quyết định tin tưởng.
2. Kiểm tra **chữ ký hoặc cơ chế bảo vệ token tương ứng** bằng khóa đáng tin; quản lý key ID và rotation an toàn.
3. Kiểm tra `iss` đúng tổ chức phát hành được phép và `aud` dành cho **API này**; token dành cho dịch vụ khác không tự hợp lệ ở API kho.
4. Kiểm tra `exp`, `nbf` nếu có, xử lý lệch đồng hồ có giới hạn; cân nhắc `iat`, policy về thời hạn tối đa và token revocation nếu cần.
5. Xác định `sub`, tenant, client, scope theo semantics của issuer và ứng dụng; **không tin các claim tự tạo nằm ngoài hợp đồng**.
6. Phân quyền **trên tài nguyên thật** sau khi xác thực, không chỉ kiểm tra token có chữ ký tốt.

**Giải mã Base64URL payload chỉ là đọc nội dung, không phải xác minh chữ ký.** Tránh chấp nhận token `alg: none` hoặc nhầm khóa công khai/khóa đối xứng do thư viện cấu hình sai. Dùng middleware/thư viện được duy trì đúng chuẩn và cấu hình trust rõ ràng.

### 3.3. Opaque token và token introspection

Không phải mọi access token đều là JWT. Một **opaque token** có thể là chuỗi không mang thông tin trực tiếp cho resource server; API hoặc gateway cần gọi authorization server/token introspection theo cơ chế đã thỏa thuận, hoặc dùng một lớp session/token cache được bảo vệ.

Điều quan trọng là **kết quả xác minh** chứ không phải token có ba đoạn phân tách bởi dấu chấm. Với introspection có cache, phải cân nhắc thời hạn, thu hồi token, độ trễ, khi dịch vụ xác thực không sẵn sàng và khả năng kiểm soát truy cập trong trạng thái lỗi.

### 3.4. OAuth và OpenID Connect không phải một việc

- **OAuth 2.0** chủ yếu là một framework cho **ủy quyền truy cập tài nguyên**; access token được API sử dụng theo giao thức và profile tương ứng.
- **OpenID Connect (OIDC)** là lớp **xác thực danh tính** xây trên OAuth 2.0, có ID token và các quy tắc xác minh danh tính của người dùng cuối.
- **ID token** có audience dành cho **client ứng dụng** và không nên bị đem thay thế access token để gọi resource API nếu API không có hợp đồng rõ cho việc đó.

Một access token có claim `scope = "reservations:confirm"` chỉ cho thấy quyền **được cấp trong phạm vi token** theo issuer; nó không chứng minh caller được xác nhận **mọi** reservation của mọi tenant. Authorization vẫn phải kiểm tra tài nguyên đích và chính sách server.

### 3.5. Xác thực client khác xác thực người dùng cuối

Khi `sales-service` gọi `warehouse-service` bằng client credentials, API có thể xác thực **ứng dụng** `sales-service`. Điều này không tự chứng minh **người dùng nào đã bấm nút**.

Nếu cần thực thi thay mặt user, phải thiết kế **delegation/on-behalf-of** hoặc một cơ chế truyền ngữ cảnh đáng tin khác. Không tin:

```json
{"actingUserId": "admin"}
```

chỉ vì request do service đã xác thực gửi. Service có thể là một principal hợp lệ nhưng vẫn phải có quyền **được ủy quyền thực hiện hành động cụ thể cho user và tài nguyên đó**.

## 4. Phân quyền: ai được làm gì, với tài nguyên nào và điều kiện gì?

**Phân quyền** (*authorization, authz*) là quyết định cho phép hoặc từ chối dựa trên **chủ thể đã xác thực, hành động, tài nguyên và ngữ cảnh hiện tại**.

Có thể mô hình hóa:

```text
allow = policy(
  principal,
  action,
  resource,
  tenant,
  resourceState,
  environment
)
```

Trong API kho:

- `principal`: `user-102` hoặc `sales-service` đã xác thực.
- `action`: `reservations:read`, `reservations:confirm`, `reservations:cancel`.
- `resource`: bản giữ hàng `res_8472`, thuộc kho và tenant cụ thể.
- `tenant`: `tenant-A` theo ranh giới quyền đã được xác minh.
- `resourceState`: `reserved`, `confirmed` hay `cancelled`.
- `environment`: chẳng hạn chính sách thời gian, vùng truy cập hoặc mức xác thực tăng cường nếu nghiệp vụ yêu cầu.

### 4.1. RBAC, ABAC và ReBAC

| Mô hình | Căn cứ ra quyết định | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **RBAC** (*Role-Based Access Control*) | Vai trò được cấp cho principal | `warehouse-operator` được phép xem và xác nhận reservation theo quyền được gắn | Chỉ xét vai trò dễ bỏ qua tenant, sở hữu và trạng thái tài nguyên |
| **ABAC** (*Attribute-Based Access Control*) | Thuộc tính của actor, tài nguyên và môi trường | Chỉ confirm khi `tenantId` khớp, `warehouseId` thuộc phạm vi và trạng thái `reserved` | Cần quản lý nguồn thuộc tính, định nghĩa policy và kiểm thử tổ hợp |
| **ReBAC** (*Relationship-Based Access Control*) | Quan hệ giữa actor và resource trong graph | Người dùng được phân công vào kho chứa reservation | Cần kiểm soát graph/quan hệ mới nhất và chi phí truy vấn |
| **Scope-based check** | Phạm vi quyền được đưa vào token | Token có `reservations:confirm` | Scope không thay thế quyền đối với từng resource và tenant |

Các mô hình có thể kết hợp. Ví dụ:

```text
permit confirm(reservation) khi:
  principal có scope "reservations:confirm"
  AND role phù hợp theo chính sách
  AND principal.tenantId = reservation.tenantId
  AND principal được phép thao tác trên reservation.warehouseId
  AND reservation.status = "reserved"
```

Ở đây điều kiện cuối liên quan **trạng thái nghiệp vụ**. Khi authz đạt mà trạng thái không hợp lệ, API có thể tách thành **lỗi xung đột nghiệp vụ `409`** thay vì mọi điều kiện đều được phân loại `403`. Ranh giới phân loại cần được công bố, nhất quán với việc không lộ thông tin cho người không có quyền.

### 4.2. Endpoint permission khác object-level permission

Sai:

```text
Người dùng có quyền "reservations:read".
GET /v1/reservations/res_8472 => cho phép bất kể res_8472 thuộc tenant nào.
```

Đúng hơn:

```text
Đã xác thực principal?
Có quyền đọc loại tài nguyên reservation?
Reservation cụ thể có thuộc tenant và phạm vi kho được phép?
Thông tin trong response có field nhạy cảm cần che?
=> chỉ khi các kiểm tra đạt mới trả representation phù hợp.
```

Lỗ hổng **Broken Object Level Authorization (BOLA)**, thường biểu hiện thành **IDOR**, xảy ra khi hệ thống tin rằng người gọi biết một ID thì có quyền truy cập object tương ứng. Thay ID trên đường dẫn từ `res_8472` sang `res_8473` không được trở thành cách đọc hoặc sửa dữ liệu tenant khác.

### 4.3. Quyền theo field và thao tác

Một người có quyền xem reservation chưa chắc được xem `internalCost` hay `customerPhone`. Người có quyền sửa ghi chú không mặc nhiên được sửa `tenantId`, `status`, `unitPrice` hoặc `approvedBy`.

Không nên triển khai cập nhật kiểu:

```javascript
// SAI: sao chép mọi thuộc tính client gửi vào dữ liệu đã tìm được.
Object.assign(reservation, request.body);
```

Thiết kế cần **allowlist field ghi được**, kiểm tra quyền theo hành động và đối tượng, rồi áp quy tắc nghiệp vụ. Đây là phòng ngừa **mass assignment/over-posting**; nó bổ sung cho authorization, không thay thế nó.

### 4.4. Phân quyền phải kiểm tra ở nguồn đáng tin

Nếu gateway đã xác thực và gắn header nội bộ chứa user/tenant, service phía sau chỉ nên tin header ấy khi:

- Đường từ client tới service không cho phép caller vượt qua gateway hoặc giả mạo header.
- Gateway **xóa/thay thế header do client tự gửi** trước khi tạo ngữ cảnh đáng tin.
- Liên lạc service-to-service có danh tính mạng/workload được bảo vệ.
- Các kiểm tra quyền không bị bỏ qua trên job nền, WebSocket, batch hoặc endpoint nội bộ.

Một header như `X-Authenticated-User` **không tự đáng tin chỉ vì tên bắt đầu bằng “Authenticated”**. Nếu service có thể bị gọi trực tiếp, nó phải tự xác minh danh tính phù hợp hoặc có một trust boundary được triển khai chắc chắn.

### 4.5. Default deny và principle of least privilege

Chính sách an toàn nên:

1. **Từ chối mặc định** khi thiếu quyết định cho phép rõ ràng.
2. Chỉ cấp quyền tối thiểu cần thiết theo hành động, tài nguyên, tenant và thời hạn.
3. Tách quyền đọc, tạo, xác nhận, hủy, quản trị và purge; không dùng một quyền `admin` quá rộng nếu không cần.
4. Kiểm tra quyền ở **mọi đường thực thi**, kể cả tác vụ nền và dữ liệu trả qua cache.
5. Đánh giá lại quyền khi điều kiện thay đổi hoặc request bị retry, không chỉ khi người dùng đăng nhập.

### 4.6. Trạng thái thay đổi giữa lúc kiểm tra và lúc ghi

Giả sử server kiểm tra quyền xác nhận khi reservation còn `reserved`, nhưng trước khi cập nhật một request khác đã chuyển nó sang `cancelled`. Authentication/authorization đúng **không giải quyết** được concurrency.

Với thao tác nhạy cảm, cần kết hợp:

- Kiểm tra phạm vi tenant và quyền trên tài nguyên thực.
- Điều kiện cập nhật nguyên tử theo trạng thái/phiên bản.
- `ETag`/`If-Match` hoặc transaction phù hợp để tránh lost update.
- Audit outcome phản ánh **kết quả đã commit**, không chỉ việc đã đi qua check quyền.

## 5. Audit: ghi bằng chứng có cấu trúc, không chỉ in log

**Kiểm toán** (*auditing*) là khả năng ghi lại và kiểm tra các sự kiện đáng quan tâm để trả lời: **ai đã làm gì, với đối tượng nào, khi nào, từ đâu/qua kênh nào, kết quả ra sao và vì sao quyết định được đưa ra?**

Audit cần thiết cho điều tra sự cố, đối soát, kiểm soát thay đổi và một số yêu cầu quản trị/tuân thủ. Tuy vậy:

- Audit **không phải authentication**: ghi `userId` do client gửi không chứng minh user đó thật.
- Audit **không phải authorization**: ghi lại một thao tác trái phép không ngăn thao tác ấy xảy ra.
- Audit **không đơn thuần là debug log**: cần schema, độ đầy đủ, bảo vệ, lưu giữ và khả năng truy vết.
- Audit **không tự chứng minh tính không thể chối bỏ tuyệt đối**; chất lượng bằng chứng phụ thuộc chuỗi tin cậy, tính toàn vẹn, thời gian và quy trình vận hành.

### 5.1. Những trường audit hữu ích

| Thuộc tính | Vai trò | Lưu ý |
| --- | --- | --- |
| `eventId` | Định danh sự kiện kiểm toán | Dùng dedup và đối chiếu, không phải mã lỗi |
| `occurredAt` | Thời điểm sự kiện xảy ra | Có timezone, đồng hồ đáng tin và độ phân giải rõ |
| `actor.type`, `actor.id` | Ai/hệ thống nào đã thực hiện | Lấy từ ngữ cảnh đã xác thực, không tin body tự khai |
| `client.id` | Ứng dụng gửi yêu cầu | Có thể khác người dùng cuối |
| `onBehalfOf` | Chủ thể được ủy quyền làm thay, nếu có | Chỉ ghi khi nguồn delegation đã được xác minh |
| `tenantId` | Phạm vi tài nguyên/actor | Không dùng làm nguồn phân quyền chỉ vì có trong event |
| `action` | Hành động nghiệp vụ hoặc quản trị | Từ danh mục ổn định |
| `resource.type`, `resource.id` | Đối tượng bị tác động | Có thể cần ẩn/giảm chi tiết theo quyền |
| `outcome` | `succeeded`, `denied`, `failed`, hoặc `accepted` khi bất đồng bộ | Không ghi “thành công” nếu chỉ mới nhận job |
| `reasonCode` | Lý do từ chối/thất bại hoặc policy rule | Dùng mã ổn định; không phụ thuộc thông điệp đã dịch |
| `requestId`, `traceId` | Liên kết với request/trace | Không phải danh tính, không tự bảo đảm event hợp lệ |
| `policyVersion` | Chính sách phân quyền được dùng khi quyết định | Hữu ích khi policy thay đổi |

Không nhất thiết public API phải trả tất cả các trường này cho consumer. Có thể chỉ trả `requestId`, còn audit đầy đủ được lưu tại hệ thống được kiểm soát. Phạm vi thu thập phải **tối thiểu đủ cho mục đích**, tránh tích lũy thông tin bí mật không cần thiết.

### 5.2. Sự kiện audit minh họa

```json
{
  "eventId": "audit_evt_7021",
  "occurredAt": "2026-11-27T09:00:05Z",
  "actor": {
    "type": "user",
    "id": "user-102"
  },
  "client": {
    "id": "sales-web"
  },
  "tenantId": "tenant-A",
  "action": "reservation.confirm",
  "resource": {
    "type": "reservation",
    "id": "res_8472"
  },
  "outcome": "succeeded",
  "requestId": "req-7021",
  "traceId": "trace-9172",
  "policyVersion": "warehouse-authz-v3"
}
```

Sự kiện này nói thao tác **đã thành công theo phạm vi commit được định nghĩa**. Khi một request chỉ được đưa vào queue, audit có thể ghi `outcome = accepted` rồi phát sự kiện khác khi worker hoàn tất; không ghi `succeeded` từ trước.

### 5.3. Phải ghi cả sự kiện bị từ chối phù hợp

Nếu chỉ ghi các thao tác thành công, việc điều tra những lần thử truy cập trái phép trở nên khó khăn. Ví dụ:

```json
{
  "eventId": "audit_evt_7022",
  "occurredAt": "2026-11-27T09:00:08Z",
  "actor": {
    "type": "service",
    "id": "sales-service"
  },
  "tenantId": "tenant-A",
  "action": "reservation.read",
  "resource": {
    "type": "reservation",
    "id": "res_9001"
  },
  "outcome": "denied",
  "reasonCode": "RESOURCE_OUT_OF_SCOPE",
  "requestId": "req-7022"
}
```

Ở request thất bại trước khi xác thực, actor có thể là `unknown`/`unauthenticated` cùng metadata kết nối phù hợp, **không tự gắn định danh hợp lệ**. Khi ghi IP hoặc thiết bị, phải cân nhắc proxy, `Forwarded`/`X-Forwarded-For` chỉ đáng tin tại ranh giới được quản lý, quyền riêng tư và thời hạn giữ.

### 5.4. Audit event không giống access log hoặc distributed trace

| Dữ liệu quan sát | Mục đích chính | Ví dụ |
| --- | --- | --- |
| **Access log** | HTTP request, status, độ trễ | `POST /reservations/... 403 48ms` |
| **Distributed trace** | Đường đi qua gateway và các service | Span gọi auth service, database và queue |
| **Metric** | Xu hướng số lượng và thời gian | Tỷ lệ `403` theo route; độ trễ p95 |
| **Audit record** | Bằng chứng nghiệp vụ/quản trị có cấu trúc | `user-102` được/không được xác nhận `res_8472` |

Các hệ thống nên **liên kết** với nhau bằng request/trace ID, nhưng không thay thế lẫn nhau. Một trace có thể bị sampling nên không đầy đủ; audit cho hành động quan trọng có thể cần chính sách thu thập **không lấy mẫu** và bảo vệ chặt hơn log debug.

### 5.5. Bảo toàn audit khi có lỗi mạng và retry

Một request có thể commit rồi client timeout. Client gửi lại với cùng `Idempotency-Key` hoặc cùng ETag; server phải phân biệt **hai lần nhận request** với **một thay đổi nghiệp vụ đã commit**.

Có thể ghi mỗi lần request ở access log, nhưng audit nghiệp vụ nên có quan hệ với transaction/event để không tạo nhầm **hai sự kiện xác nhận thành công độc lập** khi chỉ một thay đổi xảy ra. Khi cần độ tin cậy cao, cân nhắc transactional outbox hoặc cơ chế bền vững tương đương, worker retry và dedup theo event ID.

Nếu hệ thống audit không sẵn sàng, phải có chính sách: **fail closed với hành động bắt buộc có audit**, hoặc ghi bền vào outbox rồi chuyển tiếp; tránh “nuốt lỗi ghi audit” trong khi vẫn tuyên bố có thể truy vết đầy đủ.

### 5.6. Bảo vệ bản ghi kiểm toán

Audit chỉ đáng tin khi có những kiểm soát phù hợp:

- **Tính toàn vẹn:** người thực hiện hành động không mặc nhiên được quyền sửa/xóa log; phân tách trách nhiệm, giới hạn quyền ghi và truy cập.
- **Lưu giữ:** thời hạn theo chính sách thực tế, cân bằng nghĩa vụ lưu giữ với quyền riêng tư/xóa dữ liệu.
- **Thứ tự và thời gian:** đồng hồ được quản lý, sequence/offset hoặc cơ chế đối soát khi event đến trễ.
- **Bảo mật:** mã hóa truyền/lưu theo yêu cầu, tránh log mật khẩu, access token, API key, full payload nhạy cảm.
- **Khả dụng và tra cứu:** tìm theo actor, resource, action, thời gian và request ID; chỉ cho người được phép tra cứu.
- **Chống sửa đổi:** có thể dùng kho append-only, kiểm soát bất biến, chữ ký/hash chain hoặc cơ chế tương đương nếu mô hình rủi ro đòi hỏi; phải hiểu giới hạn của từng cơ chế.

Một file log text tự do không được quản lý không tự động đáp ứng các mục tiêu trên.

## 6. Luồng end-to-end: từ user đến service và audit

Giả sử nhân viên nghiệp vụ ở `tenant-A` đăng nhập qua identity provider, dùng ứng dụng bán hàng để xác nhận một bản giữ hàng:

```mermaid
sequenceDiagram
    autonumber
    actor U as Người dùng
    participant C as Ứng dụng bán hàng
    participant IDP as Identity / Authorization Server
    participant G as API Gateway
    participant S as Warehouse API
    participant DB as Reservation Store
    participant L as Audit / Outbox
    U->>C: Đăng nhập / khởi tạo phiên
    C->>IDP: Luồng xác thực phù hợp
    IDP-->>C: Token/session được cấp
    U->>C: Xác nhận res_8472
    C->>G: POST confirm + access token
    G->>G: Kiểm tra token và ranh giới tin cậy
    G->>S: Chuyển principal/claims đã được bảo vệ
    S->>DB: Nạp res_8472 trong tenant phù hợp
    S->>S: Kiểm tra scope, role, tenant, quyền object
    alt Không được phép
        S->>L: Audit denied
        S-->>G: 403 / 404 theo chính sách
        G-->>C: Lỗi có mã công khai phù hợp
    else Được phép
        S->>DB: Kiểm tra trạng thái + cập nhật nguyên tử
        S->>L: Ghi audit event bền vững theo chính sách
        S-->>G: 200 / 204 theo hợp đồng
        G-->>C: Thành công
    end
```

Sơ đồ mô tả **một cách phân tách trách nhiệm**. Nếu gateway chỉ xác thực còn service chịu trách nhiệm object-level authorization, service phải nhận **ngữ cảnh tin cậy** và không cho bỏ qua kiểm tra khi gọi trực tiếp. Nếu token được xác minh ngay tại service, không cần giả định gateway là nơi xác thực duy nhất.

### 6.1. Ai chịu trách nhiệm cho mỗi bước?

| Thành phần | Trách nhiệm ví dụ | Điều không nên giả định |
| --- | --- | --- |
| Identity provider | Đăng ký/cấp và xác minh các thông tin danh tính theo cơ chế đã chọn | IDP tự biết người dùng được sửa mọi reservation |
| Authorization server | Cấp token và phạm vi theo policy phát hành | Access token hợp lệ là đủ để truy cập mọi object |
| Gateway | Bảo vệ ranh giới, có thể validate token/rate limit | Gateway biết đầy đủ quy tắc trạng thái tài nguyên |
| Warehouse API | Kiểm tra quyền theo action/resource/tenant và nghiệp vụ; thực thi | Client tự khai `userId`/`tenantId` là đáng tin |
| Database | Cung cấp trạng thái và ràng buộc để ghi nguyên tử | Query theo ID mà không scope tenant là an toàn |
| Audit pipeline | Thu, lưu, bảo vệ và cho tra cứu event | Tracing/debug log mặc định là audit đầy đủ |
| API consumer | Gửi credential hợp lệ, xử lý status/code, không lộ secret | Có token đồng nghĩa mọi request chắc chắn thành công |

## 7. Phân biệt status 401, 403 và 404 trong hợp đồng API

HTTP status là phần consumer có thể quan sát. Cần dùng đúng ngữ nghĩa, đồng thời tránh tiết lộ thông tin nhạy cảm.

| Tình huống | Một status phù hợp | Ý nghĩa |
| --- | --- | --- |
| Không cung cấp credential cho tài nguyên cần authentication | `401 Unauthorized` | Cần thông tin xác thực hợp lệ; server trả `WWW-Authenticate` theo cơ chế |
| Bearer token hết hạn/không hợp lệ | `401 Unauthorized` | Không xác thực được request theo cơ chế đã chọn |
| Principal đã xác thực nhưng không có scope/quyền thực hiện action | `403 Forbidden` | Hiểu request nhưng từ chối cho phép |
| Không có quyền xem sự tồn tại của tài nguyên ở tenant khác | `404 Not Found` có thể được chọn | Che giấu sự tồn tại theo chính sách, không nói tài nguyên chưa từng có |
| Principal có quyền nhưng trạng thái tài nguyên không cho phép xác nhận | `409 Conflict` nếu phù hợp | Xung đột nghiệp vụ, **không tự là lỗi authentication** |
| Precondition `If-Match` sai | `412 Precondition Failed` | Điều kiện HTTP không đạt, không phải vì thiếu quyền |
| Đã được phép nhưng request vượt hạn mức | `429 Too Many Requests` khi phù hợp | Rate limit là cơ chế kiểm soát riêng |

**Tên `401 Unauthorized` dễ gây hiểu nhầm**: trong HTTP, nó gắn với nhu cầu **authentication**. Với caller đã xác thực nhưng không đủ quyền, `403` thường phản ánh rõ hơn. `404` có thể được dùng để tránh tiết lộ một tài nguyên bị cấm theo chính sách; không nên trả `403` kèm trạng thái chi tiết của tài nguyên tenant khác.

### 7.1. Ví dụ thiếu hoặc sai bearer token

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="warehouse", error="invalid_token"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/authentication-failed",
  "title": "Không thể xác thực yêu cầu",
  "status": 401,
  "code": "AUTHENTICATION_FAILED",
  "detail": "Thông tin xác thực không hợp lệ hoặc đã hết hạn."
}
```

`WWW-Authenticate` có ngữ nghĩa chuẩn và phải được dùng phù hợp với cơ chế. Với trường hợp **không có thông tin xác thực**, bearer challenge có thể chỉ chứa realm mà không cung cấp lý do `invalid_token`. Ví dụ trên dành cho trường hợp **token được gửi nhưng không hợp lệ**.

Không trả nguyên token, JWT claims nhạy cảm, khóa bí mật hoặc nguyên nhân nội bộ chi tiết vào `detail`.

### 7.2. Ví dụ đã xác thực nhưng không có quyền

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.warehouse.example/problems/insufficient-permission",
  "title": "Không được phép thực hiện thao tác",
  "status": 403,
  "code": "INSUFFICIENT_PERMISSION"
}
```

Khi dùng Bearer authentication theo profile tương ứng, server cũng có thể gửi `WWW-Authenticate` với lỗi `insufficient_scope` và scope phù hợp **nếu an toàn để công bố**. Không bắt buộc body lỗi tiết lộ toàn bộ danh sách quyền nội bộ hoặc lý do chi tiết.

### 7.3. Phản hồi lỗi là một phần contract

API có thể dùng **Problem Details (RFC 9457)** với `Content-Type: application/problem+json`. Các trường `type`, `title`, `status`, `detail` thuộc mô hình chung; `code` là **trường mở rộng do API ví dụ tự định nghĩa**.

Client nên xử lý **HTTP status + problem type hoặc code ổn định**, không parse câu tiếng Việt trong `detail`. Trường `requestId` nếu có để hỗ trợ truy vết, **không phải chứng nhận danh tính hoặc quyền**.

## 8. Thông tin bí mật: credential phải được quản lý theo vòng đời

Chương học có tên **Danh tính, xác thực và thông tin bí mật** vì nhiều cơ chế authn phụ thuộc credential/secret; nếu quản lý kém, mọi lớp phân quyền phía sau đều có thể bị lạm dụng.

### 8.1. Phân biệt ID, credential và quyền

| Dữ liệu | Có bí mật không? | Dùng để làm gì? |
| --- | --- | --- |
| `userId`, `client_id` | Thường **không phải** secret | Nhận diện principal/client |
| Mật khẩu | **Có** | Chứng minh sở hữu yếu tố kiến thức trong authentication |
| API key bí mật | **Có** | Có thể xác thực client theo hợp đồng |
| OAuth client secret | **Có** đối với confidential client | Chứng minh danh tính client theo cơ chế tương ứng |
| Bearer access token | **Phải bảo vệ như secret** | Cho phép gọi API trong phạm vi token; lộ token có thể bị dùng lại |
| Refresh token | **Rất nhạy cảm** | Xin token mới theo policy; cần lưu/rotation/revocation chặt |
| Private key, mTLS key | **Có** | Chứng minh quyền sở hữu khóa; không chia sẻ tùy ý |
| HTTP scope/role claim | Không tự là secret | Thể hiện thuộc tính/quyền đã cấp, **không thay kiểm tra authorization** |

### 8.2. Vòng đời credential

Một credential được quản lý cần có:

1. **Cấp phát:** nguồn cấp có thẩm quyền, danh tính và mục đích được xác định, quyền tối thiểu.
2. **Lưu trữ:** secret manager/key vault hoặc kho phù hợp; hạn chế quyền đọc, mã hóa/bảo vệ theo rủi ro. Không commit vào git.
3. **Phân phối:** truyền qua kênh bảo vệ; không nhúng token vào query string, URL hoặc ảnh chụp màn hình/debug log.
4. **Sử dụng:** giới hạn audience, TTL, scope, rate limit và bảo vệ khi bị lộ. Không dùng credential chung cho mọi môi trường.
5. **Rotation:** có kế hoạch đổi khóa/token, hỗ trợ thời gian chuyển tiếp hợp lý và test rollback.
6. **Thu hồi/hết hạn:** có cách vô hiệu hóa khi nghỉ việc, ứng dụng bị xâm phạm, credential bị lộ hoặc quyền thay đổi.
7. **Giám sát:** phát hiện dùng bất thường và lưu audit an toàn mà không ghi **chính giá trị secret**.

Biến môi trường có thể là một cách **cấp cấu hình** cho process, nhưng không tự là kho bí mật an toàn: secret vẫn có thể xuất hiện trong dump, màn hình quản trị, debug/log hoặc hệ thống triển khai. Không tuyên bố “đặt ở environment variable là đã được mã hóa và quản lý rotation”.

### 8.3. Khi secret bị lộ

Hành động cần dựa vào loại secret và chính sách:

- Thu hồi/vô hiệu hóa credential bị nghi lộ; cấp credential mới.
- Kiểm tra lịch sử sử dụng qua audit và metric an toàn.
- Xác định phạm vi tenant, API, thời gian và quyền bị ảnh hưởng.
- Xem xét rotation của các khóa liên quan, cập nhật client và kiểm thử.
- Không đăng lại token trong ticket, email, log hoặc response hỗ trợ.

Một `requestId` giúp truy vết sự cố nhưng không làm credential bị lộ trở nên vô hại.

## 9. Quyết định phân quyền trong hệ thống đa tenant

Ví dụ có hai bản giữ hàng:

| Reservation | Tenant | Kho | Trạng thái |
| --- | --- | --- | --- |
| `res_8472` | `tenant-A` | `WH-HCM` | `reserved` |
| `res_9001` | `tenant-B` | `WH-HN` | `reserved` |

Principal đã xác thực:

```json
{
  "principalId": "user-102",
  "tenantId": "tenant-A",
  "roles": ["warehouse-operator"],
  "scopes": ["reservations:read", "reservations:confirm"],
  "allowedWarehouses": ["WH-HCM"]
}
```

Đây là **context đáng tin đã được API xác minh/ánh xạ**, không phải payload do client gửi để tự cấp quyền.

### 9.1. Ma trận quyết định minh họa

| Request | Authentication | Authorization | Kết quả theo policy ví dụ |
| --- | --- | --- | --- |
| `GET res_8472` bằng user-102 | Hợp lệ | Tenant/kho và quyền đọc khớp | Cho phép, `200` |
| `POST res_8472/confirm` bằng user-102 | Hợp lệ | Có quyền confirm; trạng thái hợp lệ | Cho phép nếu kiểm tra giao dịch đạt |
| `GET res_9001` bằng user-102 | Hợp lệ | Tenant khác | Từ chối; có thể `404` để không lộ tài nguyên |
| `POST res_8472/confirm` với token thiếu scope confirm | Hợp lệ | Không có quyền thao tác | `403` |
| `GET res_8472` không có credential | Không xác thực | Không có principal đã xác thực | `401` + challenge phù hợp |
| `POST res_8472/confirm` khi đã `cancelled` | Hợp lệ | Có quyền thao tác | `409` do quy tắc nghiệp vụ nếu API chọn |
| `POST res_8472/confirm` với `If-Match` cũ | Hợp lệ | Có quyền thao tác | `412` nếu precondition không đạt theo quy tắc HTTP |

Nếu resource không được phép xem, API phải tránh để **sự khác nhau giữa `403`, `404`, body lỗi và thời gian trả lời** thành kênh dò tồn tại không mong muốn. Không thể bảo đảm chống mọi side channel chỉ bằng đổi HTTP status; cần chính sách dữ liệu, giới hạn truy vấn và kiểm soát hệ thống.

### 9.2. Không đặt tenant từ query string làm nguồn sự thật

Sai:

```http
GET /v1/reservations/res_9001?tenantId=tenant-B HTTP/1.1
Host: api.warehouse.example
Authorization: Bearer <token-of-tenant-A>
```

và server tin `tenantId` query để nạp dữ liệu tenant B. Đúng hơn, API dùng **principal context đáng tin** để xác định tenant được phép, rồi giới hạn truy vấn:

```text
SELECT reservation
WHERE id = requestedId
  AND tenant_id IN authorizedTenantScope(principal)
```

Đây là mô tả khái niệm; ứng dụng thực tế cần parameter binding, kiểm tra quyền theo action, trạng thái, chống SQL injection, và chính sách không để lỗi/metric làm lộ dữ liệu.

### 9.3. Pseudocode kiểm tra theo object

```typescript
async function confirmReservation(request: RequestContext) {
  const principal = await authenticate(request); // trusted context
  if (!principal) {
    throw apiProblem(401, "AUTHENTICATION_REQUIRED");
  }

  const reservation = await repository.findInAuthorizedTenantScope(
    request.params.reservationId,
    principal.allowedTenantIds
  );
  if (!reservation) {
    throw apiProblem(404, "RESERVATION_NOT_FOUND");
  }

  if (!can(principal, "reservation.confirm", reservation)) {
    await auditDecision(principal, "reservation.confirm", reservation, "denied");
    throw apiProblem(403, "INSUFFICIENT_PERMISSION");
  }

  // Update atomically with status/version conditions; simplified example.
  const outcome = await reservationService.confirmAtomically(
    reservation,
    request.headers["if-match"]
  );
  await recordAuditResultDurably(principal, reservation, outcome);
  return outcome;
}
```

Đây chỉ là **pseudocode minh họa luồng kiểm tra**, không phải một implementation sẵn sàng chạy production. Cần bảo đảm audit với nghiệp vụ có tính bền vững như cam kết, kiểm soát lỗi trước/sau commit, xử lý `If-Match` theo HTTP, ẩn thông tin theo quyền, và không cho phép ghi vào resource đã đổi trạng thái giữa các bước.

## 10. Danh tính khi service gọi service hoặc thực thi job nền

Trong hệ thống tích hợp, nhiều thao tác không xuất phát trực tiếp từ phiên người dùng:

- Scheduler đồng bộ tồn kho mỗi 5 phút.
- Worker xử lý một job khôi phục dữ liệu.
- API gateway gọi service nội bộ.
- Service thanh toán gọi service hóa đơn.

Khi đó, **workload identity** là một principal thực sự cần được xác thực và phân quyền. Không dùng một tài khoản `admin` chung không có quyền giới hạn và không thể phân biệt thao tác của từng service.

### 10.1. Xác thực service không tự mang theo quyền của user

Giả sử `sales-service` đã được xác thực bằng mTLS, nhưng muốn xác nhận reservation thay mặt `user-102`. Server cần xác định:

1. `sales-service` có được **gọi** hành động `reservation.confirm` không?
2. Nó đang hành động **cho chính service** hay **thay mặt user-102**?
3. Nếu thay mặt user, nguồn delegation và thời hạn/đối tượng được **xác minh** ra sao?
4. Quyền của user và quyền của service được kết hợp thế nào? Không được **nâng quyền ngầm**.
5. Audit phải ghi **service actor** và **on-behalf-of subject** thế nào cho đúng nguồn?

Một mô hình audit có thể là:

```json
{
  "actor": {"type": "service", "id": "sales-service"},
  "onBehalfOf": {"type": "user", "id": "user-102"},
  "action": "reservation.confirm",
  "resource": {"id": "res_8472"},
  "outcome": "succeeded"
}
```

**Không ghi `onBehalfOf` từ một field tùy ý trong JSON** nếu server chưa xác minh delegation. Khi job chạy hàng giờ sau, quyền của người khởi tạo có thể thay đổi; hệ thống phải xác định rõ có đánh giá lại quyền khi thực thi hay sử dụng một authorization grant được phê duyệt có hạn theo hợp đồng.

### 10.2. Hàng đợi và event cũng là ranh giới tin cậy

Nhận một message từ broker không đủ để giả định nó được phát bởi service được phép. Tùy mô hình rủi ro, cần bảo vệ quyền publish/consume, danh tính service, integrity và nguồn của message; kiểm soát replay/dedup, scope tenant và authorization ở consumer.

Một message có `actorId` không tự chứng minh actor ấy hợp lệ. Audit ở consumer phải phản ánh **nhà phát message đã xác minh** và chính sách áp dụng, không sao chép mọi claim từ payload không đáng tin.

## 11. Hiệu năng và độ tin cậy không được làm sai ranh giới

### 11.1. Cache authentication/authorization có điều kiện

Kiểm tra token từ xa hoặc tính quan hệ phân quyền có thể tốn thời gian. Cache có thể giúp hiệu năng nhưng phải xác định:

- Cache theo **token/principal/tenant/scope/resource/action**, không dùng mỗi `userId` chung chung nếu thiếu ngữ cảnh.
- Thời hạn cache không vượt cam kết về thu hồi quyền/token nếu cơ chế yêu cầu.
- Khi role hoặc sở hữu object thay đổi, cần invalidation hoặc chấp nhận giới hạn stale theo policy rõ.
- Không cache “permit” cho một object rồi áp dụng cho object khác.
- Không dùng dữ liệu cache của tenant A để trả tenant B.

Nếu authorization service mất kết nối, một hệ thống nhạy cảm thường chọn **deny/fail closed** theo chính sách thay vì tự động cho phép để tăng tỷ lệ `2xx`. Nhưng cần thiết kế chế độ dự phòng hợp lý để không làm toàn bộ hệ thống ngừng hoạt động vì một phụ thuộc chưa được chuẩn bị.

### 11.2. Audit có chi phí vận hành riêng

Audit cho mọi lần đọc dữ liệu khối lượng lớn có thể tạo tải đáng kể. Cần phân loại **sự kiện bắt buộc ghi đầy đủ** (thay đổi quyền, thao tác nhạy cảm, truy cập dữ liệu có yêu cầu kiểm toán) và log/metric vận hành có thể tổng hợp, sampling theo rủi ro. Không được dùng “lý do hiệu năng” để ngừng ghi sự kiện mà hợp đồng/chính sách bắt buộc.

Tách pipeline audit khỏi đường trả response chỉ an toàn khi dữ liệu đã được **lưu bền trước hoặc cùng commit** theo mức bảo đảm yêu cầu; nếu xếp hàng không bền rồi báo thành công, sự kiện có thể mất khi process chết.

### 11.3. Lỗi phân quyền và retry

`401` do token hết hạn có thể dẫn tới **luồng cấp mới token** theo cơ chế phù hợp, không phải retry vô hạn với token cũ. `403` thường không được khắc phục chỉ bằng retry y nguyên. `404` có thể là do chính sách che tài nguyên. Một `5xx` không tự cho phép retry một `POST` có side effect; phải xét idempotency/đối soát.

Consumer cần phân biệt **lỗi xác thực**, **lỗi thiếu quyền**, **xung đột nghiệp vụ** và **lỗi phụ thuộc**, vì hành động khôi phục khác nhau.

## 12. Hợp đồng OpenAPI cho yêu cầu xác thực và phản hồi lỗi

Ví dụ OpenAPI 3.1 dưới đây dùng OAuth 2.0 **client credentials** làm cơ chế machine-to-machine minh họa. Với người dùng cuối, flow đăng nhập/ủy quyền có thể khác và cần được đặc tả riêng; không mặc định client credentials đại diện cho user đã đăng nhập.

```yaml
openapi: 3.1.0
info:
  title: Warehouse Reservation API
  version: "1.0"
components:
  securitySchemes:
    warehouseOAuth:
      type: oauth2
      flows:
        clientCredentials:
          tokenUrl: https://auth.example.test/oauth2/token
          scopes:
            reservations:read: Đọc reservation được cấp quyền
            reservations:confirm: Xác nhận reservation được cấp quyền
paths:
  /v1/reservations/{reservationId}:
    get:
      security:
        - warehouseOAuth: [reservations:read]
      parameters:
        - in: path
          name: reservationId
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Reservation được phép xem
        "401":
          description: Không xác thực được caller
        "403":
          description: Caller không đủ quyền đọc
        "404":
          description: Không có hoặc không công bố tài nguyên
  /v1/reservations/{reservationId}/confirm:
    post:
      security:
        - warehouseOAuth: [reservations:confirm]
      parameters:
        - in: path
          name: reservationId
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Xác nhận thành công theo hợp đồng
        "401":
          description: Không xác thực được caller
        "403":
          description: Không có quyền xác nhận reservation này
        "404":
          description: Không có hoặc không công bố tài nguyên
        "409":
          description: Trạng thái nghiệp vụ không cho phép xác nhận
```

Đây là **bản rút gọn** để minh họa security scheme và response, chưa đủ cho production: cần request/response schema, `application/problem+json`, `If-Match`/idempotency khi áp dụng, tenant policy, rate limit, auditing và mô tả rõ quyền theo resource.

**OpenAPI khai báo scope không tự thực thi authorization.** Nếu implementation chỉ kiểm tra scope `reservations:confirm` mà bỏ qua tenant/object, vẫn có lỗ hổng. Tài liệu hợp đồng phải nói rõ **quyền thao tác được ràng buộc theo tài nguyên**.

## 13. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai? | Cách hiểu đúng |
| --- | --- | --- |
| “Có `userId` là đã xác thực.” | ID có thể do caller tự khai | Cần credential/phiên đã được xác minh |
| “Token giải mã ra được thì hợp lệ.” | Decode không xác minh chữ ký, issuer, audience hoặc thời hạn | Validate đầy đủ theo trust configuration |
| “OAuth 2.0 và OIDC là một.” | OAuth tập trung vào delegated authorization; OIDC thêm lớp authentication | Phân biệt access token với ID token |
| “Có scope `admin` thì đọc mọi tenant.” | Scope/role không đủ để xác định quyền theo resource | Kiểm tra tenant, quan hệ và trạng thái |
| “UUID khó đoán nên không cần kiểm quyền.” | ID lộ qua log, link hoặc chia sẻ | Mỗi object request cần authorization |
| “Gateway đã authn thì service không cần authz.” | Gateway có thể không biết object/tenant/state | Bảo vệ ranh giới và enforce quyền ở đúng nơi |
| “`403` nghĩa là chưa đăng nhập.” | Caller có thể đã xác thực nhưng bị từ chối | Phân biệt `401` và `403` đúng HTTP |
| “Audit log là debug log.” | Debug log có thể bị sampling hoặc thiếu actor/outcome | Audit cần schema và độ bền/toàn vẹn phù hợp |
| “Ghi `actorId` từ body là đủ audit.” | Caller có thể giả mạo actor | Lấy principal từ ngữ cảnh đã xác thực |
| “Credential nằm trong biến môi trường là an toàn tuyệt đối.” | Có thể lộ qua dump, log, pipeline, quyền hệ điều hành | Quản lý secret theo vòng đời |
| “Đã cấp quyền lúc bắt đầu request thì mọi ghi sau đó hợp lệ.” | Trạng thái/quyền có thể đổi; có race condition | Kiểm tra đúng thời điểm và ghi nguyên tử |
| “Audit mọi request thành công là đủ.” | Thiếu bằng chứng từ chối và thao tác thất bại | Ghi sự kiện theo chính sách với outcome |

## 14. Ma trận kiểm thử hợp đồng và bảo mật

| ID | Bối cảnh thử | Kết quả cần quan sát |
| --- | --- | --- |
| IAM-01 | Request không có credential đến endpoint bắt buộc authn | `401` và challenge phù hợp; không thực hiện thao tác |
| IAM-02 | Bearer token hết hạn | `401` với lỗi công khai an toàn; không nhận actor từ claim chưa xác minh |
| IAM-03 | JWT có chữ ký không hợp lệ | Từ chối; không chỉ decode payload rồi chấp nhận |
| IAM-04 | Token hợp lệ nhưng `aud` dành cho API khác | Từ chối, không coi token issuer hợp lệ là đủ |
| IAM-05 | Token hợp lệ nhưng scope không có `reservations:confirm` | `403` theo hợp đồng; không xác nhận |
| IAM-06 | Có scope nhưng object thuộc tenant khác | Từ chối theo object-level authorization; không lộ dữ liệu tenant khác |
| IAM-07 | Caller thay ID ở path sang reservation khác | Không đọc/sửa nếu ngoài quyền; ngăn BOLA/IDOR |
| IAM-08 | Caller giả mạo `X-User-Id: admin` | Không thay đổi principal đã xác thực |
| IAM-09 | Caller giả mạo header tenant từ phía ngoài gateway | Header không được tin; kiểm tra tenant từ ngữ cảnh đã bảo vệ |
| IAM-10 | Có quyền đọc reservation nhưng thiếu quyền xác nhận | Cho đọc theo policy, từ chối thao tác confirm |
| IAM-11 | Có quyền confirm nhưng trạng thái `cancelled` | Từ chối theo quy tắc nghiệp vụ, không ghi thành công |
| IAM-12 | Có quyền nhưng `If-Match` đã cũ | `412` nếu điều kiện HTTP không đạt; không ghi đè |
| IAM-13 | Body cố gán `isApproved=true` hoặc `tenantId` | Field không được cấp quyền ghi; ngăn mass assignment |
| IAM-14 | Service đã xác thực nhưng tự khai `onBehalfOf=admin` | Không công nhận delegation thiếu bằng chứng |
| IAM-15 | mTLS workload hợp lệ nhưng service không có quyền action | Từ chối ở tầng authz; mTLS không cấp mọi quyền |
| IAM-16 | Token bị thu hồi/quyền vừa thay đổi trong thời gian cache | Hành vi tuân TTL/invalidation/revocation policy được công bố |
| IAM-17 | Gọi nhiều lần cùng request với idempotency key | Không nhân đôi side effect; audit phản ánh đúng sự kiện nghiệp vụ |
| IAM-18 | Request bị từ chối do thiếu quyền | Audit có outcome `denied` theo yêu cầu, actor từ nguồn đáng tin |
| IAM-19 | Request thất bại trước authn | Audit phù hợp với actor `unauthenticated`, không gắn giả danh user |
| IAM-20 | Request tạo job bất đồng bộ | Audit phân biệt `accepted` với `succeeded`/`failed` của worker |
| IAM-21 | Audit sink tạm không sẵn dùng | Thực thi theo policy fail-closed hoặc outbox bền vững; không mất bằng chứng bắt buộc |
| IAM-22 | Token/API key xuất hiện trong request | Không xuất hiện trong response lỗi, access log và trace |
| IAM-23 | Caller tenant A tra audit của tenant B | Không lộ event ngoài quyền |
| IAM-24 | Role bị hạ quyền trong lúc job chạy | Hành vi theo chính sách reauthorization/delegation đã công bố |
| IAM-25 | Gateway và service xử lý hai ngữ cảnh identity khác nhau | Phát hiện mismatch; không cho nâng quyền im lặng |
| IAM-26 | SDK nhận `401`, `403`, `404` | Phân loại đúng và không retry mù |
| IAM-27 | Client dùng OIDC ID token thay access token | Resource API từ chối nếu không được phát token phù hợp cho audience/API |
| IAM-28 | Audit event có `requestId` đúng nhưng actor không xác minh | Không coi requestId là bằng chứng xác thực |

### 14.1. Tiêu chí chấp nhận dạng Given–When–Then

```text
AC-IAM-01: Tenant isolation
Given principal user-102 đã xác thực và thuộc tenant-A
And   res_9001 thuộc tenant-B
When  user-102 GET /v1/reservations/res_9001
Then  API từ chối theo chính sách 403/404 đã công bố
And   không trả dữ liệu hoặc metadata nhạy cảm của tenant-B
And   audit ghi nhận attempt nếu chính sách yêu cầu

AC-IAM-02: Scope không thay object authorization
Given token có scope reservations:confirm
And   principal không được phân công kho chứa res_8472
When  principal POST /v1/reservations/res_8472/confirm
Then  API không xác nhận reservation
And   response phản ánh lỗi phân quyền phù hợp

AC-IAM-03: Audit attribution
Given sales-service được xác thực bằng workload identity
And   không có bằng chứng delegation của user-102
When  service gửi body {"actingUserId":"user-102"}
Then  hệ thống không coi user-102 là actor đã xác thực
And   audit ghi actor thực là sales-service, hoặc từ chối theo policy

AC-IAM-04: Token không hợp lệ
Given JWT có aud của một resource server khác
When  token được gửi tới warehouse-api
Then  không có principal hợp lệ được thiết lập cho API này
And   request không thực hiện hành động có side effect
```

Kiểm thử phải quan sát **trạng thái database, outcome nghiệp vụ và audit**, không chỉ HTTP status. Các bài kiểm tra truy cập chéo tenant cần chạy trong môi trường được cấp phép, trên tài nguyên kiểm thử; không sử dụng dữ liệu thật ngoài quyền để thử nghiệm.

## 15. Bài tập tình huống

### Tình huống 1 — Client tự đặt user ID

API nhận `X-User-Id: manager-01` rồi cấp quyền duyệt đơn vì manager có trong database.

**Phân tích:** Đây chỉ là **nhận diện tự khai**, chưa phải authentication. Server phải xác minh credential/ngữ cảnh đáng tin, xác định principal rồi kiểm tra quyền duyệt theo resource. Không tin header từ client không kiểm soát.

### Tình huống 2 — Access token hợp lệ nhưng truy cập tenant khác

Token do đúng issuer phát hành và còn hạn, scope cho phép `reservations:read`. Caller thử đọc `res_9001` của tenant khác.

**Phân tích:** Authentication có thể thành công nhưng **authorization phải từ chối** vì object nằm ngoài phạm vi. Đường dẫn ID và scope không trao quyền với mọi object. API có thể dùng `404` để tránh lộ sự tồn tại khi chính sách yêu cầu.

### Tình huống 3 — Service gọi thay mặt người dùng

`sales-service` dùng client credential và gửi JSON có `userId: "user-102"` để xác nhận đơn.

**Phân tích:** Credential chứng minh **service**, không chứng minh user trong body. Nếu cần ủy quyền người dùng, dùng delegation/context đã xác minh; audit phân biệt service actor và user on-behalf-of.

### Tình huống 4 — `401` hay `403`?

Request A không có token; request B có token hợp lệ nhưng thiếu quyền hủy reservation.

**Phân tích:** A thường nhận **`401`** kèm `WWW-Authenticate` phù hợp. B thường nhận **`403`** vì đã xác thực nhưng không được phép. Nếu API che tài nguyên ngoài quyền, có thể trả `404` theo chính sách.

### Tình huống 5 — Đã ghi audit là thành công nhưng job thất bại

API nhận yêu cầu purge, ghi `outcome: succeeded` rồi trả `202 Accepted`. Worker sau đó báo lỗi.

**Phân tích:** `202` mới là **đã nhận xử lý**, chưa hoàn tất. Audit phải phân biệt `accepted`, `running`, `failed` hoặc `succeeded` theo vòng đời job; đừng ghi nhận thành công sớm.

### Tình huống 6 — Secret có trong log

Ứng dụng ghi toàn bộ header của request để debug, trong đó có `Authorization: Bearer ...`.

**Phân tích:** Đây là rò rỉ credential. Phải che/loại token khi log và trace, kiểm soát quyền xem log, rotation/thu hồi nếu đã lộ, và rà soát các nơi copy secret.

### Tình huống 7 — Vai trò admin sau khi nghỉ việc

Nhân viên bị gỡ quyền, nhưng authorization cache vẫn giữ `permit` nhiều giờ.

**Phân tích:** Cần hợp đồng về thu hồi, TTL/invalidation và cache key gắn đúng principal/resource/action/tenant. Tốc độ thu hồi quyền là yêu cầu nghiệp vụ/bảo mật, không chỉ là chi tiết tối ưu hiệu năng.

### Tình huống 8 — Audit ghi username từ body

Một request bị từ chối vì token không hợp lệ nhưng audit lại ghi actor là username do request gửi.

**Phân tích:** Bằng chứng audit sai nguồn. Khi authn thất bại, ghi `unauthenticated` và dữ liệu kết nối có kiểm soát; không gán danh tính đã được chứng minh dựa trên lời khai không đáng tin.

## 16. Checklist thiết kế API bảo vệ tài nguyên

1. **Danh tính:** principal là người dùng, service hay workload? Có định danh ổn định trong phạm vi issuer/tenant?
2. **Ranh giới tin cậy:** claim nào từ nguồn được xác minh, claim nào do client tự khai? Header gateway có chống giả mạo?
3. **Xác thực:** credential/token được validate issuer, audience, chữ ký, hạn và policy phù hợp? Có phân biệt access token với ID token?
4. **Secret:** có TLS, lưu trữ, phân phối, rotation, thu hồi, che log và giới hạn quyền?
5. **Phân quyền:** kiểm tra action, object, tenant, role/scope/attributes và trạng thái tại đúng thời điểm?
6. **Object-level authorization:** thay ID trên URI có thể đọc/sửa object khác ngoài quyền không?
7. **Field-level authorization:** response và update có che/cấm các field nhạy cảm, tránh mass assignment?
8. **Delegation:** service-to-service có phân biệt actor và user được ủy quyền, không tin `onBehalfOf` tự khai?
9. **HTTP:** `401`/`403`/`404`/`409`/`412` được phân biệt đúng và có response lỗi máy đọc được?
10. **Audit schema:** actor, action, resource, tenant, outcome, timestamp và request ID có đáng tin?
11. **Audit reliability:** bản ghi quan trọng có được lưu bền, chống sửa, đối soát khi retry và bảo vệ quyền tra cứu?
12. **Hiệu năng/khả dụng:** cache authz có policy hết hạn/thu hồi rõ; xử lý lỗi auth service và audit sink theo rủi ro?
13. **Tương thích:** thay scope, policy, error code, token issuer hoặc yêu cầu authentication có kế hoạch nâng cấp consumer?
14. **Kiểm thử:** có test cross-tenant, IDOR/BOLA, invalid token, thiếu scope, spoof header, delegation, audit failure và secret leakage?

## Ghi nhớ

**Nhận diện** trả lời “chủ thể đang được gọi là ai?”. **Xác thực** trả lời “bằng chứng nào chứng minh chủ thể đó?”. **Phân quyền** trả lời “chủ thể đã xác thực có được làm hành động này trên tài nguyên này trong ngữ cảnh hiện tại không?”. **Kiểm toán** trả lời “có thể truy vết và kiểm tra điều gì thực sự xảy ra, với mức tin cậy nào?”.

Trong một API tích hợp, bốn lớp này phải **liên kết nhưng không đánh đồng**: identity đến từ nguồn có thể xác minh; credential được bảo vệ theo vòng đời; authorization áp trên từng tài nguyên và tenant; audit ghi sự kiện bằng chứng đáng tin và được bảo vệ. Một hợp đồng như vậy vừa ngăn truy cập ngoài quyền, vừa hỗ trợ điều tra và vận hành khi hệ thống mở rộng, thay đổi phiên bản hoặc gặp lỗi.
