# Thực hiện thao tác vận hành có phân quyền và bằng chứng kiểm toán

Trong một Internal Developer Platform (IDP), thao tác tạo dịch vụ, cấp tài nguyên, triển khai và thay đổi quyền truy cập đều có thể ảnh hưởng đến nhiều nhóm. Một thao tác chỉ được xem là vận hành tốt khi đúng người thực hiện, đúng phạm vi tài nguyên, có phê duyệt phù hợp và để lại bằng chứng đủ để truy vết. Bài thực hành này giúp người học vận hành một dịch vụ mẫu theo nguyên tắc quyền tối thiểu, kiểm tra cả hành động được phép lẫn hành động bị từ chối, sau đó thu thập bằng chứng từ nhật ký kiểm toán.

Bài học thuộc chương **Thực hành** của module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Module xem IDP như một sản phẩm nội bộ giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua các lộ trình chuẩn; vì vậy các thao tác trong bài tập trung vào luồng self-service, ranh giới trách nhiệm giữa nhóm phát triển và nhóm nền tảng, cùng khả năng kiểm soát và quan sát hoạt động vận hành.

## Mục tiêu

Sau bài thực hành, người học có thể:

- Phân biệt quyền của Developer, Service Owner, Platform Operator và Auditor trong một quy trình vận hành IDP.
- Kiểm tra danh tính, vai trò và phạm vi quyền trước khi thực hiện thao tác.
- Gửi yêu cầu cấp quyền tạm thời theo đúng dịch vụ, môi trường, lý do và thời hạn.
- Thực hiện luồng phê duyệt và triển khai có kiểm soát; nhận biết hành động bị chính sách từ chối.
- Truy vấn nhật ký kiểm toán để chứng minh ai đã làm gì, trên tài nguyên nào, vào thời điểm nào và theo quyết định chính sách nào.
- Thu hồi quyền thử nghiệm và dọn dẹp tài nguyên mà vẫn giữ lại bằng chứng cần thiết.

## Bối cảnh và phạm vi bài lab

Bạn đang tham gia nhóm `team-payments`, vận hành dịch vụ mẫu `invoice-api`. Nhóm cần triển khai phiên bản `1.4.2` lên môi trường `staging`, sau đó chuẩn bị một lần phát hành lên `production`. Một Developer cần quyền triển khai staging trong thời gian ngắn. Service Owner chịu trách nhiệm xem xét phát hành production. Platform Operator quản lý việc cấp quyền có giới hạn và cấu hình nền tảng. Auditor chỉ đọc bằng chứng để kiểm tra quy trình.

Sử dụng môi trường sandbox hoặc tenant thực hành do khóa học cung cấp. Không thực hiện bài lab trên production thật, không dùng dữ liệu khách hàng, không đưa token hoặc secret vào tài liệu, ảnh chụp màn hình hay nhật ký. Tên vai trò và đường dẫn API dưới đây là hợp đồng minh họa; nếu IDP của phòng lab dùng tên lệnh hoặc giao diện khác, hãy ánh xạ từng thao tác sang chức năng tương đương và ghi lại tên thao tác thực tế.

### Vai trò và ranh giới quyền

| Vai trò | Quyền cần có trong bài lab | Thao tác không được tự thực hiện |
|---|---|---|
| Developer | Xem service catalog, tạo yêu cầu dịch vụ, yêu cầu quyền, triển khai vào môi trường được cấp | Tự cấp quyền, sửa chính sách toàn cục, tự phê duyệt phát hành production |
| Service Owner | Xem thay đổi của dịch vụ mình sở hữu, phê duyệt hoặc từ chối yêu cầu phát hành | Cấp quyền quản trị nền tảng hoặc phê duyệt thay đổi ngoài phạm vi dịch vụ |
| Platform Operator | Xử lý yêu cầu cấp quyền, cấu hình tài nguyên theo chính sách, thu hồi quyền | Dùng quyền rộng cho công việc thường ngày hoặc tự phê duyệt yêu cầu của chính mình |
| Auditor | Đọc, lọc và xuất nhật ký kiểm toán trong phạm vi được giao | Tạo dịch vụ, thay đổi quyền, triển khai hoặc sửa/xóa bằng chứng |

Quyền phải gắn với chủ thể, tài nguyên và môi trường cụ thể. Ví dụ, quyền `deploy` cho `invoice-api` ở `staging` không đồng nghĩa với quyền triển khai mọi dịch vụ hoặc triển khai production. Nếu nền tảng hỗ trợ thời hạn, hãy đặt quyền tạm thời và thời điểm hết hạn ngay khi tạo yêu cầu.

### Điều kiện tiên quyết

- Có URL truy cập IDP sandbox và bốn tài khoản hoặc phiên đăng nhập đại diện cho bốn vai trò trong bảng trên. Có thể dùng tài khoản thử nghiệm riêng cho từng vai trò.
- Service catalog có một template dịch vụ đã được phê duyệt, chẳng hạn `http-service`.
- Có quyền xem yêu cầu, trạng thái triển khai và nhật ký kiểm toán trong phạm vi tenant thực hành.
- Có một mã yêu cầu thay đổi hoặc ticket thử nghiệm để liên kết các sự kiện, ví dụ `CHG-LAB-008`.
- Đồng hồ máy trạm và nền tảng được đồng bộ thời gian. Ghi thời gian theo UTC khi đối chiếu log.

Nếu môi trường không cấp sẵn bốn tài khoản, giảng viên hoặc quản trị viên phòng lab cần chuẩn bị các danh tính này trước. Không tự nâng quyền tài khoản cá nhân để thay thế cho bước chuẩn bị.

## Quy trình thực hành

### Bước 1. Xác minh danh tính và quyền hiện tại

Đăng nhập bằng tài khoản Developer. Trên giao diện IDP, mở trang hồ sơ hoặc phiên đăng nhập và ghi lại danh tính, nhóm, vai trò, tenant và thời điểm đăng nhập. Tiếp theo, mở trang quyền truy cập hoặc công cụ kiểm tra quyền để kiểm tra ít nhất ba hành động:

1. Đọc service catalog.
2. Triển khai `invoice-api` lên `staging`.
3. Thay đổi role binding hoặc triển khai lên `production`.

Nếu môi trường có API kiểm tra quyền, có thể dùng các yêu cầu minh họa sau (thay host, token và endpoint bằng giá trị của sandbox):

```http
GET /v1/me
GET /v1/authorization/check?action=catalog.read
GET /v1/authorization/check?action=deployment.create&resource=service/invoice-api&environment=staging
GET /v1/authorization/check?action=deployment.create&resource=service/invoice-api&environment=production
```

Ghi lại kết quả `allow` hoặc `deny`, vai trò được xét và mã chính sách nếu hệ thống trả về. Không chụp hoặc sao chép access token. Nếu quyền được kiểm tra qua giao diện, lưu ảnh chụp kết quả đã che thông tin nhạy cảm.

**Kết quả mong đợi:** Developer đọc được catalog. Quyền triển khai staging chỉ có nếu đã được cấp trước; quyền thay đổi role binding và triển khai production bị từ chối. Nếu sandbox có cấu hình khác, ghi lại cấu hình thực tế và giải thích khác biệt trước khi tiếp tục.

### Bước 2. Tạo yêu cầu dịch vụ từ template chuẩn

Vẫn dùng tài khoản Developer, mở service catalog và chọn template đã được phê duyệt. Tạo yêu cầu cho dịch vụ `invoice-api` với thông tin tối thiểu:

| Trường | Giá trị thực hành |
|---|---|
| Service name | `invoice-api` |
| Owner group | `team-payments` |
| Template | `http-service` hoặc template tương đương đã được duyệt |
| Initial environment | `staging` |
| Change reference | `CHG-LAB-008` |
| Purpose | Thực hành luồng cấp quyền và phát hành có kiểm soát |

Kiểm tra phần preview trước khi gửi. Xác nhận template tạo ra cấu trúc repository, pipeline, cấu hình quan sát và chính sách mặc định theo chuẩn của nền tảng. Không tự thêm secret thật hoặc mở quyền truy cập công khai. Gửi yêu cầu và lưu lại request ID, service ID, người gửi và trạng thái ban đầu.

**Kết quả mong đợi:** Yêu cầu được ghi nhận với đúng owner group, template và môi trường. Nếu dịch vụ đã tồn tại trong sandbox, dùng dịch vụ được chỉ định sẵn và ghi ID của nó; không tạo bản trùng.

### Bước 3. Gửi yêu cầu quyền triển khai staging có thời hạn

Trong phiên Developer, mở chức năng yêu cầu quyền truy cập. Yêu cầu quyền `deploy` trên đúng tài nguyên `service/invoice-api`, môi trường `staging`, với thời hạn ngắn theo chính sách phòng lab (ví dụ hai giờ). Điền lý do và liên kết ticket `CHG-LAB-008`.

Ví dụ cấu trúc dữ liệu yêu cầu để đối chiếu với biểu mẫu của IDP:

```json
{
  "subject": "user:developer-lab",
  "role": "deploy",
  "resource": "service/invoice-api",
  "environment": "staging",
  "expiresAt": "<UTC time within the lab policy>",
  "reason": "Deploy version 1.4.2 to staging for lab validation",
  "changeReference": "CHG-LAB-008"
}
```

Đảm bảo `subject` là danh tính của chính bạn được IDP xác thực, không phải giá trị tùy ý do người gửi tự khai báo. Nếu hệ thống tự điền chủ thể từ phiên đăng nhập, giữ nguyên cơ chế đó. Gửi yêu cầu và lưu request ID. Trạng thái cần là `pending` hoặc trạng thái chờ phê duyệt tương đương.

**Kết quả mong đợi:** Yêu cầu nêu rõ ai cần quyền gì, trên tài nguyên nào, ở môi trường nào, vì sao và trong bao lâu. Yêu cầu không bao gồm quyền production, quyền quản trị tenant hoặc phạm vi wildcard.

### Bước 4. Kiểm tra hành động bị từ chối

Trước khi Platform Operator xử lý yêu cầu, dùng phiên Developer thử một thao tác ngoài phạm vi, chẳng hạn tự tạo role binding cho mình hoặc triển khai `invoice-api` lên `production`. Chỉ thực hiện trong sandbox và dừng ngay khi hệ thống trả về kết quả từ chối.

Ví dụ yêu cầu minh họa:

```http
POST /v1/role-bindings
Content-Type: application/json

{
  "subject": "user:developer-lab",
  "role": "platform-admin",
  "resource": "tenant/*"
}
```

**Kết quả mong đợi:** IDP từ chối thao tác, thường bằng HTTP `403` hoặc trạng thái `denied`. Kết quả cần có mã tương quan (correlation ID) hoặc mã sự kiện để truy vết. Không thử né chính sách bằng tài khoản khác, token khác hoặc cách gọi API trực tiếp.

Ghi lại thời điểm, hành động, tài nguyên, quyết định và mã tương quan. Đây là bằng chứng quan trọng: hệ thống kiểm soát tốt cần ghi nhận cả hành động bị từ chối, không chỉ những thao tác thành công.

### Bước 5. Platform Operator xử lý yêu cầu quyền

Đăng xuất hoặc chuyển sang phiên riêng của Platform Operator. Mở hàng đợi yêu cầu truy cập và tìm request ID ở Bước 3. Trước khi phê duyệt, kiểm tra:

- Người yêu cầu thuộc nhóm sở hữu hoặc nhóm được phép vận hành dịch vụ.
- Quyền yêu cầu là `deploy`, phạm vi đúng `invoice-api` và `staging`.
- Thời hạn nằm trong giới hạn chính sách và có thể tự hết hiệu lực.
- Lý do và ticket tham chiếu có thể kiểm chứng.
- Người xử lý không phải là người yêu cầu; nếu chính sách yêu cầu phê duyệt hai người, đã có đủ người phê duyệt độc lập.

Nếu mọi điều kiện hợp lệ, phê duyệt yêu cầu. Nếu có điều kiện không hợp lệ, từ chối và ghi rõ lý do. Không mở rộng phạm vi hoặc kéo dài thời hạn chỉ để làm cho thao tác dễ thực hiện hơn.

Sau khi phê duyệt, kiểm tra role binding được tạo ra. Xác nhận chủ thể, role, resource, environment, người cấp, thời điểm cấp và `expiresAt`. Nếu IDP hỗ trợ quyền tạm thời theo phiên hoặc Just-in-Time access, xác nhận quyền được kích hoạt theo cơ chế đó.

**Kết quả mong đợi:** Quyền triển khai chỉ áp dụng cho `invoice-api` ở `staging` và có thời điểm hết hạn rõ ràng. Sự kiện phê duyệt và sự kiện cấp quyền có thể truy vấn riêng, liên kết được với request ID và `CHG-LAB-008`.

### Bước 6. Thực hiện triển khai staging và thử lại ngoài phạm vi

Quay lại phiên Developer. Làm mới phiên hoặc quyền nếu IDP yêu cầu. Kiểm tra lại quyền triển khai staging, sau đó tạo deployment cho phiên bản `1.4.2` từ artifact đã được pipeline chuẩn tạo ra. Không tải binary không rõ nguồn gốc hoặc bỏ qua bước kiểm tra của pipeline.

Ghi lại deployment ID, commit hoặc artifact digest, môi trường đích, người khởi tạo, trạng thái pipeline và kết quả kiểm tra sau triển khai. Chạy health check hoặc smoke test do template cung cấp. Nếu bài lab có endpoint kiểm tra, chỉ dùng endpoint staging được cấp.

Tiếp tục kiểm tra hai trường hợp:

1. Developer triển khai `invoice-api` lên `production`.
2. Developer triển khai một dịch vụ khác trong tenant.

Hai thao tác này phải bị từ chối nếu quyền được cấp đúng phạm vi. Lưu lại quyết định và mã tương quan của từng lần kiểm tra. Nếu một thao tác được cho phép, dừng lab, ghi nhận sai lệch và báo người quản lý sandbox để sửa policy hoặc role binding trước khi đi tiếp.

**Kết quả mong đợi:** Deployment staging thành công và hai thao tác ngoài phạm vi bị từ chối. Bằng chứng triển khai liên kết được với người khởi tạo, artifact, request hoặc change reference và thời điểm thực hiện.

### Bước 7. Service Owner xem xét phát hành production

Đăng nhập bằng phiên Service Owner của `team-payments`. Mở yêu cầu phát hành production cho `invoice-api`. Kiểm tra commit hoặc artifact digest, kết quả pipeline, smoke test staging, thay đổi cấu hình, kế hoạch rollback và ticket `CHG-LAB-008`.

Service Owner quyết định phê duyệt hoặc từ chối theo tiêu chí của nhóm. Nếu phê duyệt, xác nhận IDP ghi nhận người phê duyệt và thời điểm. Deployment production (nếu được mô phỏng trong lab) phải được thực hiện qua pipeline hoặc service identity được nền tảng kiểm soát; Developer không nhận quyền production lâu dài chỉ vì có yêu cầu phát hành được duyệt.

Nếu sandbox không cho phép phát hành production, giữ yêu cầu ở trạng thái mô phỏng hoặc dùng bước phê duyệt dry-run. Không tự chuyển sang môi trường thật để hoàn tất bài tập.

**Kết quả mong đợi:** Quyết định phát hành có chủ thể phê duyệt, lý do và bằng chứng kiểm tra trước phát hành. Quy trình phê duyệt không làm thay đổi quyền Developer đã cấp ở Bước 5.

### Bước 8. Auditor truy vấn và lập gói bằng chứng

Đăng nhập bằng phiên Auditor. Truy vấn nhật ký theo `CHG-LAB-008`, service ID, request ID hoặc các correlation ID đã ghi lại. Nếu hệ thống hỗ trợ truy vấn API, endpoint minh họa có thể tương tự:

```http
GET /v1/audit/events?changeReference=CHG-LAB-008
GET /v1/audit/events?resource=service/invoice-api&from=<UTC>&to=<UTC>
```

Đối chiếu các sự kiện theo trình tự thời gian. Gói bằng chứng cần có tối thiểu:

| Bằng chứng | Trường cần xác minh |
|---|---|
| Yêu cầu dịch vụ | Request ID, template, owner group, người gửi, thời điểm và trạng thái |
| Yêu cầu truy cập | Subject, role, resource, environment, lý do, thời hạn, ticket |
| Quyết định cấp quyền | Người phê duyệt, quyết định, policy ID/version, thời điểm và phạm vi binding |
| Hành động bị từ chối | Actor, action, resource, decision=`deny`, lý do hoặc policy rule, correlation ID |
| Triển khai staging | Deployment ID, actor hoặc service identity, artifact digest, environment, kết quả kiểm tra |
| Quyết định phát hành | Service Owner, quyết định, lý do, liên kết bằng chứng kiểm tra |
| Thu hồi hoặc hết hạn quyền | Role binding ID, người hoặc cơ chế thu hồi, thời điểm và trạng thái cuối |

Một sự kiện kiểm toán hữu ích nên có actor, action, resource, timestamp, outcome, policy reference và correlation ID. Với thao tác thay đổi trạng thái, cần có change/request reference và thông tin before/after phù hợp. Kiểm tra log không chứa token, mật khẩu, private key hoặc giá trị secret. Nếu cần xuất báo cáo, chỉ xuất các trường cần cho bài lab và lưu vào vị trí được phép của sandbox.

**Kết quả mong đợi:** Auditor có thể dựng lại chuỗi yêu cầu → phê duyệt → cấp quyền → triển khai → quyết định phát hành → thu hồi/hết hạn mà không cần mượn tài khoản của người thực hiện.

## Sơ đồ luồng thao tác

```mermaid
sequenceDiagram
    actor Dev as Developer
    participant IDP as IDP và Policy Engine
    actor Op as Platform Operator
    actor Owner as Service Owner
    actor Audit as Auditor

    Dev->>IDP: Tạo yêu cầu quyền staging có thời hạn
    IDP-->>Dev: Request ID, trạng thái pending
    Dev->>IDP: Thử cấp platform-admin
    IDP-->>Dev: Deny và correlation ID
    Op->>IDP: Xem xét và phê duyệt quyền giới hạn
    IDP-->>Dev: Role binding staging có expiresAt
    Dev->>IDP: Triển khai invoice-api lên staging
    IDP-->>Dev: Deployment ID và kết quả pipeline
    Dev->>IDP: Thử production và dịch vụ khác
    IDP-->>Dev: Deny theo phạm vi quyền
    Owner->>IDP: Phê duyệt hoặc từ chối phát hành
    Audit->>IDP: Truy vấn các sự kiện liên quan
    IDP-->>Audit: Nhật ký và bằng chứng kiểm toán
```

## Bằng chứng cần nộp

Tạo một thư mục hoặc báo cáo lab với cấu trúc gợi ý sau. Dùng ID và giá trị đã che thông tin nhạy cảm; không đưa token, secret hoặc dữ liệu cá nhân thật vào gói nộp.

```text
lab-008-evidence/
  01-identity-and-permissions.md
  02-service-request.md
  03-temporary-access-request.md
  04-denied-action.md
  05-access-approval.md
  06-staging-deployment.md
  07-release-decision.md
  08-audit-timeline.csv
  09-cleanup.md
```

Trong `08-audit-timeline.csv`, nên có các cột `timestamp_utc`, `actor`, `action`, `resource`, `environment`, `decision`, `request_id`, `correlation_id`, `policy_reference` và `change_reference`. Nếu một trường không được nền tảng cung cấp, ghi `not_available` và giải thích trong báo cáo thay vì tự tạo dữ liệu.

## Tiêu chí xác nhận hoàn thành

Đối chiếu kết quả với các tiêu chí sau:

- [ ] Đã xác minh danh tính và quyền của Developer trước khi thao tác.
- [ ] Yêu cầu dịch vụ gắn với template được duyệt và đúng owner group.
- [ ] Yêu cầu quyền chỉ bao gồm `deploy` cho `invoice-api` ở `staging`, có lý do, ticket và thời hạn.
- [ ] Thao tác tự cấp quyền quản trị hoặc thao tác ngoài phạm vi bị từ chối và có sự kiện kiểm toán.
- [ ] Platform Operator phê duyệt đúng yêu cầu, có danh tính người xử lý và dấu thời gian.
- [ ] Developer triển khai được staging; production và dịch vụ khác vẫn bị từ chối trong phiên Developer.
- [ ] Service Owner có quyết định phát hành độc lập và có bằng chứng kiểm tra trước phát hành.
- [ ] Auditor truy vấn được chuỗi sự kiện bằng request ID, change reference hoặc correlation ID.
- [ ] Log có đủ actor, action, resource, timestamp, outcome và policy reference; không lộ secret.
- [ ] Quyền tạm thời đã được thu hồi hoặc xác nhận hết hạn; tài nguyên sandbox được dọn dẹp theo hướng dẫn.

Nếu một tiêu chí không đạt, đính kèm bằng chứng lỗi, xác định bước phát sinh và trạng thái thực tế. Không đánh dấu hoàn thành chỉ dựa trên ảnh chụp màn hình trạng thái cuối nếu thiếu lịch sử quyết định.

## Dọn dẹp an toàn

1. Dùng phiên Platform Operator để thu hồi role binding tạm thời sau khi đã lưu bằng chứng. Nếu cơ chế hết hạn tự động được dùng, kiểm tra trạng thái hết hạn và xác nhận quyền không còn hiệu lực.
2. Dùng phiên Developer kiểm tra lại quyền staging; kết quả cần là `deny` sau khi thu hồi hoặc hết hạn. Kiểm tra production vẫn bị từ chối.
3. Xóa dịch vụ và tài nguyên sandbox nếu bài lab yêu cầu và tài khoản có quyền phù hợp. Xác nhận không còn pipeline chạy, môi trường tạm hoặc tài nguyên tính phí.
4. Giữ lại audit events và báo cáo theo chính sách lưu trữ của phòng lab. Không xóa log để làm sạch môi trường.
5. Đóng ticket thử nghiệm, đăng xuất các phiên vai trò và xóa token tạm khỏi biến môi trường hoặc credential store theo hướng dẫn của nền tảng.

Nếu không có quyền xóa tài nguyên hoặc log cần được giữ theo retention policy, ghi nhận trạng thái và chuyển yêu cầu cho người quản lý sandbox. Không dùng tài khoản khác để vượt qua quyền dọn dẹp.

## Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và xử lý |
|---|---|---|
| `401 Unauthorized` | Phiên đăng nhập hết hạn, token sai tenant hoặc credential không còn hợp lệ | Đăng nhập lại đúng tenant; kiểm tra danh tính bằng trang hồ sơ; không chia sẻ token để nhờ người khác kiểm tra |
| `403 Forbidden` khi triển khai staging | Yêu cầu chưa được duyệt, role binding chưa đồng bộ, sai resource/environment hoặc quyền đã hết hạn | Tra cứu request ID và role binding; xác minh phạm vi và `expiresAt`; yêu cầu Operator xử lý nếu có sai lệch |
| Có thể triển khai production bằng phiên Developer | Role quá rộng, kế thừa quyền ngoài dự kiến hoặc policy gán nhầm scope | Dừng thao tác; lưu correlation ID; báo Platform Operator kiểm tra role inheritance và policy; không tiếp tục phát hành |
| Yêu cầu vẫn ở trạng thái pending | Thiếu người phê duyệt, sai hàng đợi hoặc điều kiện policy chưa đủ | Kiểm tra owner group, approver và thông báo policy; không tự phê duyệt bằng tài khoản khác |
| Không tìm thấy audit event | Bộ lọc thời gian sai múi giờ, truy vấn sai tenant hoặc tìm bằng request ID không đúng | Chuyển khoảng thời gian sang UTC; tìm bằng correlation ID và resource ID; xác nhận phạm vi đọc của Auditor |
| Audit event thiếu actor hoặc correlation ID | Thành phần phát sinh sự kiện chưa truyền context hoặc log mapping chưa đầy đủ | Lưu event ID và thời điểm; báo nhóm vận hành nền tảng kiểm tra instrumentation; không tự suy đoán actor |
| Quyền đã thu hồi nhưng vẫn thao tác được | Cache quyền, token cũ hoặc phiên chưa làm mới | Làm mới phiên theo quy trình; kiểm tra quyết định authorization mới; yêu cầu Operator xác nhận trạng thái binding và cache |

## Câu hỏi suy ngẫm

1. Vì sao quyền `deploy` cần giới hạn đồng thời theo chủ thể, dịch vụ, môi trường và thời hạn? Điều gì có thể xảy ra nếu chỉ giới hạn theo vai trò chung?
2. Bằng chứng nào chứng minh một thao tác bị từ chối bởi policy engine, và vì sao sự kiện từ chối cũng cần được lưu?
3. Service Owner phê duyệt phát hành khác gì với Platform Operator cấp quyền truy cập? Hai quyết định này nên được liên kết bằng dữ liệu nào?
4. Nếu audit log chỉ ghi `deployment succeeded` mà không có actor, artifact digest hoặc correlation ID, Auditor sẽ không thể xác minh điều gì?
5. Trong IDP của nhóm bạn, quyền tạm thời được thu hồi theo thao tác thủ công, TTL hay cơ chế Just-in-Time? Làm thế nào để chứng minh quyền đã thực sự hết hiệu lực?

## Kết quả mong đợi cuối bài

Người học hoàn thành một luồng vận hành có kiểm soát cho `invoice-api`: yêu cầu quyền staging có giới hạn, được người có thẩm quyền phê duyệt, triển khai staging thành công, từ chối các hành động vượt phạm vi, có quyết định phát hành của Service Owner và có gói bằng chứng để Auditor tái dựng toàn bộ diễn biến. Quyền thử nghiệm được thu hồi hoặc hết hạn và tài nguyên sandbox được xử lý theo chính sách. Qua đó, người học thấy được cách IDP kết hợp self-service với phân quyền, phê duyệt và khả năng kiểm toán trong vận hành nền tảng.
