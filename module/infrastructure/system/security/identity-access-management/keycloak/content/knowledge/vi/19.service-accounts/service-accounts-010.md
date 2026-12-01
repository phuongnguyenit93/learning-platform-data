# Không dùng token máy với máy thay danh tính người dùng

## Mục tiêu và tình huống cần giải quyết

Một hệ thống dùng Keycloak có thể xác thực cả người dùng lẫn dịch vụ. Tuy nhiên, chứng minh một tiến trình là `report-worker` khác với chứng minh một yêu cầu do người dùng Lan thực hiện. Nếu API trộn hai loại danh tính, dịch vụ có quyền rộng có thể trở thành con đường để người dùng vượt qua phân quyền.

Sau bài này, người học có thể:

- Phân biệt danh tính của service account, client và người dùng trong một lời gọi API.
- Chọn giữa quyền riêng của dịch vụ và luồng giữ ngữ cảnh người dùng.
- Thiết kế chính sách không cho token máy với máy vượt qua yêu cầu xác thực người dùng.
- Ghi nhận tác nhân thực thi và người khởi tạo trong audit mà không biến dữ liệu do caller gửi thành bằng chứng xác thực.

Bài học thuộc chương Service accounts của nền tảng quản lý danh tính Keycloak; các ví dụ áp dụng cho API, gateway, worker và hệ thống đa tenant, độc lập với ngôn ngữ lập trình.

## 1. Token hợp lệ chưa trả lời đầy đủ câu hỏi “ai được làm gì?”

Trong luồng `client_credentials`, client xác thực với máy chủ cấp quyền để lấy access token cho quyền đã được cấp cho client. Luồng này không thực hiện đăng nhập tương tác của một người dùng. Có thể có người khởi động tiến trình, nhưng sự hiện diện của người đó không tự trở thành danh tính người dùng trong token. Đây là bản chất của client credentials theo [RFC 6749, mục 4.4](https://www.rfc-editor.org/rfc/rfc6749.html#section-4.4).

Giả sử có ba thành phần:

| Thành phần | Danh tính cần quản lý | Ví dụ quyền |
|---|---|---|
| Người dùng Lan | Người dùng trong realm `workforce` | Xem báo cáo của tenant A |
| Ứng dụng cổng thông tin | OIDC client `report-portal` | Tham gia luồng đăng nhập và gọi API theo cấu hình |
| Worker tạo báo cáo | Service account của client `report-worker` | Đọc công việc đã được phê duyệt và ghi kết quả |

Cùng một API có thể phục vụ cả ba, nhưng chính sách cho từng hành động phải làm rõ loại principal được chấp nhận. `Principal` là thực thể được hệ thống xác thực và dùng để ra quyết định truy cập.

Ví dụ, token của worker chứng minh quyền của worker. Nó không chứng minh rằng Lan đang đăng nhập, đã hoàn tất MFA, đồng ý xuất dữ liệu, hay được xem dữ liệu của tenant được ghi trong request.

Một quyết định cho phép cần kết hợp:

```text
Cho phép = token hợp lệ
           AND loại principal phù hợp
           AND quyền thực hiện hành động
           AND quyền trên tài nguyên và tenant cụ thể
           AND các điều kiện nghiệp vụ đang được đáp ứng
```

Không thành phần nào trong biểu thức này được thay thế chỉ bằng kết luận “chữ ký JWT đúng”.

## 2. Đọc token mà không nhầm client với người dùng

Trong Keycloak, service account được gắn với OIDC client. Khi bật client authentication và khả năng service account, client có thể lấy token bằng `client_credentials`. Role của service account và role scope mappings của client cùng giới hạn các role được đưa vào token; protocol mapper quyết định cách biểu diễn claim. Xem [hướng dẫn quản trị Keycloak về service account](https://www.keycloak.org/docs/latest/server_admin/index.html#_service_accounts).

Một payload minh họa đã rút gọn:

```json
{
  "iss": "https://id.example.test/realms/workforce",
  "sub": "f71ad7b0-service-account-id",
  "aud": ["report-api"],
  "azp": "report-worker",
  "preferred_username": "service-account-report-worker",
  "resource_access": {
    "report-api": {
      "roles": ["report-job-execute"]
    }
  }
}
```

Đây là ví dụ về cấu trúc dự kiến của một deployment, không phải tập claim bắt buộc trong mọi cấu hình. Payload bỏ qua các claim thời gian để tập trung vào danh tính và quyền; token thực tế vẫn phải được kiểm tra thời hạn.

Cách diễn giải trong ví dụ:

- `iss` xác định realm phát hành token mà API đã cấu hình tin cậy.
- `sub` xác định subject của token. Ở đây subject là service account, không phải Lan.
- `aud` phải phù hợp với API nhận token. Token dành cho API khác không trở nên hợp lệ chỉ vì dùng chung realm.
- `azp` thể hiện client được ủy quyền trong ngữ cảnh token này; không phải định danh người dùng cuối.
- Role `report-job-execute` chỉ là đầu vào cho chính sách nghiệp vụ của `report-api`.

Các quy tắc diễn giải dưới đây là thiết kế kiểm soát ở ứng dụng dựa trên sự phân biệt principal:

1. Dùng cặp issuer và subject đã xác minh để tra danh tính; không dùng email làm khóa xác thực lâu dài.
2. Không phân loại người dùng và máy chỉ dựa vào việc token có `sub`: cả hai đều có thể có subject.
3. Không suy luận rằng có `azp` nghĩa là token máy. Token trong luồng người dùng cũng có thể gắn với client.
4. Không dùng tiền tố `service-account-` trong tên hiển thị làm ranh giới bảo mật. Tên là dữ liệu thuận tiện để đọc, không phải chính sách nhận dạng đáng tin cậy.
5. Nếu cần phân loại principal, dùng ánh xạ được quản trị kiểm soát, chẳng hạn danh mục service account theo `(issuer, subject)`. Nếu dùng claim tùy chỉnh, việc phát hành claim phải được giới hạn và bảo vệ tại issuer; caller không được tự chọn giá trị.

Không giả định access token luôn chứa một claim chuẩn tên `grant_type` hay `is_human`. API phải có hợp đồng claim và cơ chế phân loại được thiết kế rõ ràng.

## 3. Sai lầm phổ biến: worker trở thành đại diện tùy ý cho người dùng

Xét API tải báo cáo:

```http
GET /tenants/tenant-b/reports/revenue
Authorization: Bearer <access-token-cua-report-worker>
X-User-Id: lan
```

Nếu API chỉ kiểm tra worker có role đọc báo cáo rồi ghi audit rằng Lan đã đọc, hệ thống mắc hai lỗi:

- Quyền của worker được dùng thay cho quyền truy cập tài nguyên của Lan.
- Header tự khai được nâng thành bằng chứng về danh tính người thực hiện.

Một người dùng ở tenant A có thể yêu cầu backend tải báo cáo của tenant B. Backend giữ credential hợp lệ, gọi API bằng quyền rộng rồi chuyển dữ liệu về caller. API đích nhìn thấy service account có quyền nên chấp nhận. Đây là một dạng **confused deputy**: thành phần có đặc quyền bị điều khiển để thực hiện hành động ngoài quyền của bên khởi tạo.

```mermaid
sequenceDiagram
    actor User as Người dùng tenant A
    participant Portal as Backend cổng thông tin
    participant KC as Keycloak
    participant API as Report API
    User->>Portal: Yêu cầu báo cáo tenant B
    Portal->>KC: Xác thực report-worker bằng client credentials
    KC-->>Portal: Access token của service account
    Portal->>API: Token worker + tenant B + userId tự khai
    Note over API: Chỉ kiểm tra role máy, bỏ qua quyền người dùng
    API-->>Portal: Dữ liệu tenant B
    Portal-->>User: Trả dữ liệu ngoài quyền người dùng
```

Việc dùng HTTPS, mạng nội bộ hay secret mạnh bảo vệ các phần khác của hệ thống nhưng không sửa được lỗi phân quyền trên. Token xác thực đúng worker; quyết định nghiệp vụ đã dùng sai danh tính.

Một biến thể khác là API `/me` nhận token worker, sau đó đọc `userId` trong query để quyết định “me” là ai. Với hợp đồng thông thường của `/me`, chủ thể phải được rút ra từ ngữ cảnh người dùng đã xác thực. Nếu hệ thống có API hỗ trợ quản trị tra cứu người khác, hãy định nghĩa quyền quản trị đó rõ ràng trong một thao tác riêng.

## 4. Chọn luồng theo chủ thể của hành động

Trước khi chọn grant hoặc thiết kế endpoint, hãy xác định hành động đang sử dụng quyền của ai.

| Tình huống | Chủ thể phân quyền chính | Thiết kế phù hợp |
|---|---|---|
| Job ban đêm tổng hợp số liệu đã được phép xử lý | Dịch vụ | Service account với phạm vi dữ liệu và hành động được cấp rõ ràng |
| Lan xem báo cáo của mình trong portal | Người dùng Lan | Luồng đăng nhập người dùng; API kiểm tra quyền của Lan |
| Backend gọi API khác để hoàn tất yêu cầu của Lan | Người dùng và dịch vụ trung gian theo chính sách | Giữ ngữ cảnh người dùng bằng token phù hợp hoặc cơ chế ủy quyền đã kiểm soát |
| Worker xử lý yêu cầu xuất dữ liệu đã được phê duyệt | Worker thực thi; quyền tạo job đã được kiểm tra trước | Job đáng tin cậy gắn với yêu cầu được cấp quyền; worker dùng danh tính riêng |
| Nhân viên hỗ trợ thao tác thay người dùng | Tác nhân hỗ trợ và người được hỗ trợ | Quy trình đặc quyền riêng có giới hạn, lý do và audit |

### 4.1. Hành động của hệ thống

Đối với việc đồng bộ danh mục, dọn dữ liệu hết hạn hoặc nhận job từ hàng đợi, service account là chủ thể hợp lý. Thiết kế role mô tả hành động của máy, chẳng hạn `catalog-sync` hoặc `report-job-execute`, rồi giới hạn tenant và tài nguyên mà dịch vụ được phép xử lý.

Không cần tạo một “người dùng robot” để giả lập việc đăng nhập của người thật. Cũng không cần gắn một người dùng bất kỳ vào audit để làm cho sự kiện trông giống thao tác tương tác.

### 4.2. Hành động theo quyền người dùng

Nếu Lan chủ động xem dữ liệu, hệ thống cần ngữ cảnh xác thực người dùng thích hợp, thường bắt đầu từ luồng Authorization Code với PKCE theo loại ứng dụng. API phải kiểm tra token dành cho chính nó và quyền của subject trên dữ liệu được yêu cầu.

Khi backend gọi downstream, có thể chuyển tiếp access token nếu token thực sự dành cho downstream và kiến trúc cho phép; không gửi token đến mọi dịch vụ. Khi cần token có audience hoặc scope khác, hãy xem xét token exchange trong phạm vi hỗ trợ của phiên bản Keycloak và chính sách đã cấu hình.

Token exchange không tự tạo ra một người dùng từ credential của máy. Đổi token của service account sang token dành cho API khác không phải bằng chứng rằng Lan đã đăng nhập. Khả năng exchange, delegation và impersonation khác nhau theo tính năng và phiên bản; phải xác định semantics và quyền được cấp trước khi sử dụng. Xem [tài liệu token exchange của Keycloak](https://www.keycloak.org/securing-apps/token-exchange).

### 4.3. Delegation và impersonation cần hợp đồng riêng

Delegation giữ ý nghĩa rằng một tác nhân đang hành động thay một chủ thể khác. Impersonation có thể khiến bên nhận nhìn thấy chủ thể được đại diện mà không phân biệt được tác nhân thực tế trong ngữ cảnh đó. Các khái niệm này được phân biệt trong [RFC 8693, mục 1.1](https://www.rfc-editor.org/rfc/rfc8693.html#section-1.1).

Vì vậy, không xem việc thêm `X-User-Id`, sửa tên subject trong dữ liệu ứng dụng hoặc gán role “user” cho service account là triển khai delegation. Một cơ chế hợp lệ cần quy định ít nhất: ai được đại diện ai, hành động nào, audience nào, trong bao lâu, có cần sự đồng ý hay phê duyệt không, và bằng chứng nào API đích kiểm tra.

## 5. Thiết kế API để từ chối sai loại principal

Một mô hình dễ kiểm soát là định nghĩa hợp đồng xác thực và phân quyền cho từng nhóm hành động:

| Thao tác | Loại principal được chấp nhận | Kiểm tra bổ sung |
|---|---|---|
| `GET /me/reports` | Người dùng | Báo cáo thuộc quyền của subject và tenant hợp lệ |
| `POST /report-jobs` | Người dùng hoặc luồng ủy quyền được hỗ trợ | Quyền yêu cầu xuất, phạm vi dữ liệu và hạn mức |
| `POST /internal/report-jobs/{id}/execute` | Service account được cho phép | Quyền thực thi, job hợp lệ, tenant và trạng thái job |
| `GET /admin/users/{id}/reports` | Principal có quyền quản trị tương ứng | Lý do truy cập, giới hạn tenant, audit đặc quyền |

Tách endpoint là một lựa chọn thiết kế giúp chính sách dễ đọc; tên đường dẫn `/internal` không tự tạo ra cơ chế bảo vệ. Nếu một endpoint chấp nhận nhiều loại principal, các nhánh chính sách phải tường minh và có cùng mức kiểm soát tài nguyên.

Pseudocode dưới đây minh họa thứ tự quyết định, không phụ thuộc framework:

```text
function getMyReports(request):
    token = verifyAccessToken(
        bearer = request.authorization,
        trustedIssuer = configuredIssuer,
        allowedAlgorithms = configuredAlgorithms,
        requiredAudience = "report-api",
        checkTimeValidity = true
    )

    identity = resolvePrincipal(token.issuer, token.subject)
    require(identity.kind == HUMAN_USER)
    require(hasPermission(identity, "report-read-self"))

    tenant = resolveAuthorizedTenant(identity, request.route.tenant)
    return repository.findReports(
        tenantId = tenant.id,
        ownerSubject = identity.subject
    )
```

`resolvePrincipal` phải dựa trên dữ liệu tin cậy, không tạo principal từ body request. `resolveAuthorizedTenant` kiểm tra quan hệ thành viên và quyền trên tenant được yêu cầu. Nếu quan hệ này được mang trong token, claim cũng phải được kiểm soát tại nguồn cấp và phù hợp chính sách cập nhật quyền.

Pseudocode cố ý rút gọn: triển khai thật cần xử lý lỗi, tra khóa từ issuer đã cấu hình, kiểm soát cache, claim bắt buộc và hành vi khi hệ thống tra cứu danh tính không sẵn sàng. Không lấy URL khóa tùy ý do token chưa xác thực chỉ định.

Khi xác thực thất bại, API thường trả `401`. Khi token đã xác thực nhưng principal không được phép thực hiện hành động, thường trả `403` theo hợp đồng API. Tránh “fallback” tự xin token service account có quyền rộng sau khi token người dùng bị từ chối: fallback đó sẽ biến từ chối phân quyền thành đường vòng truy cập.

## 6. Tác vụ bất đồng bộ: giữ nguồn gốc yêu cầu, không giả danh người khởi tạo

Xuất một báo cáo lớn có thể chạy lâu hơn thời hạn access token của Lan. Cách xử lý không phải lưu token người dùng vô thời hạn hoặc thay nó bằng token máy rồi tuyên bố worker chính là Lan.

Một thiết kế job có thể thực hiện như sau:

1. API xác thực Lan và kiểm tra quyền tạo job cho tenant, bộ lọc và loại dữ liệu cụ thể.
2. API lưu bản ghi job trong kho tin cậy, với định danh người khởi tạo lấy từ ngữ cảnh đã xác thực.
3. Hàng đợi chỉ mang định danh job hoặc dữ liệu được bảo vệ tính toàn vẹn theo thiết kế.
4. Worker xác thực bằng service account riêng, tải job và kiểm tra điều kiện thực thi.
5. API lưu kết quả gắn với job và tenant; người tải kết quả phải được kiểm tra quyền tại thời điểm tải.

Ví dụ bản ghi nghiệp vụ do server tạo:

```json
{
  "job_id": "export-2026-00128",
  "tenant_id": "tenant-a",
  "requested_by": {
    "issuer": "https://id.example.test/realms/workforce",
    "subject": "lan-user-id"
  },
  "action": "export-own-reports",
  "resource_filter": {
    "owner_subject": "lan-user-id",
    "period": "2026-10"
  },
  "authorization_policy": "report-export-v3",
  "status": "approved-for-execution"
}
```

Đây là schema ứng dụng minh họa, không phải định dạng token của Keycloak. `requested_by` giúp truy vết nguồn gốc yêu cầu. Bản thân field này không cấp quyền cho worker làm mọi việc mà người dùng đó có thể làm.

Worker cần được giới hạn vào job đã phê duyệt, chống sửa tenant, lọc lại tài nguyên, quản lý thời hạn job và chống thực thi lặp gây tác dụng phụ. Không chỉ dựa vào một cờ `approved-for-execution` mà caller có thể tự gửi vào hàng đợi.

Đối với thay đổi quyền sau khi job được tạo, sản phẩm phải chọn chính sách rõ ràng:

- Kiểm tra lại quyền hiện tại trước khi thực thi, phù hợp với dữ liệu nhạy cảm hoặc quyền có thể bị thu hồi nhanh.
- Hoặc cho phép hoàn thành một lệnh đã được phê duyệt trong phạm vi và thời hạn xác định, nếu nghiệp vụ chấp nhận mô hình đó.

Dù chọn mô hình nào, việc token ban đầu hết hạn không tự quyết định toàn bộ vòng đời của lệnh nghiệp vụ. Chính sách thực thi, thu hồi và tải kết quả phải được định nghĩa riêng; thao tác nhạy cảm có thể cần phê duyệt hoặc xác thực người dùng lại.

## 7. Audit phải tách tác nhân, người khởi tạo và đối tượng bị tác động

Một sự kiện có thể được ghi như sau:

```json
{
  "event": "report.export.completed",
  "actor": {
    "kind": "service_account",
    "client_id": "report-worker",
    "subject": "f71ad7b0-service-account-id"
  },
  "initiator": {
    "kind": "user",
    "subject": "lan-user-id"
  },
  "tenant_id": "tenant-a",
  "job_id": "export-2026-00128",
  "policy": "report-export-v3",
  "result": "success",
  "correlation_id": "req-8c21"
}
```

`actor` được lấy từ principal thực sự đã xác thực. `initiator` được lấy từ bản ghi yêu cầu tin cậy đã liên kết, thay vì header do caller tự khai. Với batch thuần hệ thống, có thể không tồn tại người khởi tạo; không tạo một danh tính người dùng giả để điền field bắt buộc.

Tương tự, `target_user_id` trong yêu cầu quản trị là đối tượng bị tác động, không phải actor. Một quản trị viên đổi trạng thái tài khoản của Lan không có nghĩa Lan tự thực hiện thay đổi đó.

Ghi nhận định danh, kết quả quyết định, tenant và mã tương quan đủ để điều tra; không ghi toàn bộ bearer token hoặc client secret vào log. Nếu gateway chuyển ngữ cảnh người dùng cho backend, phải có cơ chế xác thực gateway và bảo vệ tính toàn vẹn của ngữ cảnh; chỉ xóa header từ Internet rồi chèn lại chưa thay thế được mô hình tin cậy đầy đủ.

## 8. Áp dụng ranh giới trong cấu hình Keycloak và vận hành

Những lựa chọn dưới đây là một mẫu thiết kế cho hệ thống báo cáo đang xét:

- Tách client phục vụ đăng nhập người dùng và client dành cho worker khi trách nhiệm, credential và vòng đời khác nhau.
- Gán cho service account role thực thi job, không gán role quản trị realm chỉ để tránh lỗi thiếu quyền.
- Giới hạn role scopes, audience và quyền của từng dịch vụ; kiểm tra token thực tế sau thay đổi mapper hoặc composite role.
- Giữ credential của worker trong môi trường thực thi được kiểm soát, có cơ chế xoay vòng; không đưa client secret vào trình duyệt hoặc ứng dụng không thể bảo mật secret.
- Không coi việc dùng MFA khi quản trị cấu hình client là bằng chứng MFA cho các lời gọi `client_credentials` của client sau đó.
- Với đa tenant, xác định rõ worker phục vụ tenant nào và nguồn dữ liệu nào chứng minh quyền đó. Một client dùng chung nhiều tenant đòi hỏi kiểm soát tài nguyên ở từng job và từng truy vấn.
- Định nghĩa hành vi khi principal không phân loại được hoặc quan hệ tenant không tra cứu được. Không mặc định cho phép vì request đến từ mạng nội bộ.

Keycloak quản lý việc phát hành token và các role được cấu hình. API nghiệp vụ vẫn chịu trách nhiệm diễn giải quyền đối với báo cáo, chủ sở hữu, tenant và trạng thái công việc. Bổ sung một role có cùng tên với role người dùng không tự biến service account thành người dùng.

## 9. Các tình huống cần kiểm chứng khi triển khai

Bảng này là tiêu chí kiểm chứng thiết kế; các kịch bản chưa được chạy trên một hệ thống thực tế trong phạm vi bài học.

| Kịch bản | Kết quả mong đợi |
|---|---|
| Token worker đúng chữ ký, đúng audience gọi `/me/reports` | Bị từ chối nếu endpoint chỉ dành cho người dùng |
| Token worker gọi endpoint thực thi với job hợp lệ thuộc phạm vi được cấp | Được xử lý bằng danh tính worker, audit giữ người khởi tạo từ job |
| Token worker kèm `X-User-Id: admin` | Header không cấp thêm quyền và không thay actor |
| Token người dùng tenant A yêu cầu báo cáo tenant B | Bị từ chối dù token chưa hết hạn |
| Token hợp lệ nhưng dành cho API khác | Bị từ chối khi kiểm tra audience |
| Worker đổi `tenant_id` hoặc bộ lọc sau khi job được phê duyệt | Bị từ chối bởi kiểm soát tính toàn vẹn và phạm vi job |
| Client được gán thêm role rộng ngoài dự kiến | Chính sách vẫn chặn sai loại principal; cấu hình quyền phải được phát hiện và sửa |
| Không có principal người dùng nhưng thao tác yêu cầu xác thực lại | Không dùng token máy để vượt điều kiện xác thực người dùng |
| Người dùng bị thu hồi quyền sau khi tạo job | Xử lý đúng chính sách kiểm tra lại hoặc phạm vi lệnh đã phê duyệt đã công bố |

Dấu hiệu thiết kế đúng là mỗi hành động đều có câu trả lời nhất quán: principal nào đang thực thi, đang dùng quyền của ai, được giới hạn ở dữ liệu nào và audit chứng minh điều đó bằng nguồn tin cậy nào. Token máy với máy bảo vệ danh tính của dịch vụ; khi hành động cần danh tính hoặc quyền của người dùng, hệ thống phải giữ và kiểm tra ngữ cảnh người dùng bằng cơ chế được thiết kế cho mục đích đó.