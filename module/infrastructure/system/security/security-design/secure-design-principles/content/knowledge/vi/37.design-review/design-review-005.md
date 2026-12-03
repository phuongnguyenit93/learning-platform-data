# Tìm đường bypass control

> **Chương:** Design review  
> **Mô-đun:** SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES  
> **Định hướng:** Áp dụng đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, xử lý lỗi theo hướng bảo vệ, phân tích ranh giới tin cậy và giảm bề mặt tấn công để đánh giá quyết định kiến trúc trước khi triển khai.

## 1. Bypass control là gì và vì sao phải tìm ngay trong design review?

**Security control** là cơ chế, quy trình hoặc ràng buộc nhằm ngăn ngừa, phát hiện hoặc giảm tác động của hành vi không được phép. Ví dụ: xác thực, kiểm tra quyền theo tài nguyên, giới hạn tốc độ, chữ ký thông điệp, xác minh đầu vào, mã hóa, phê duyệt thao tác và audit.

**Bypass control** xảy ra khi một yêu cầu hoặc chuỗi thao tác đạt được tác động vốn phải chịu một kiểm soát bảo mật nhưng lại đi qua con đường mà kiểm soát đó không được thực thi hoặc bị áp dụng sai ngữ cảnh.

Điều quan trọng: bypass không nhất thiết là "phá" một thuật toán. Các lỗi kiến trúc thường gặp là:

- API gateway kiểm tra danh tính, nhưng service còn một đường gọi trực tiếp.
- Endpoint HTTP kiểm tra quyền, còn consumer của message queue ghi cùng dữ liệu nhưng không kiểm tra.
- Route mới kiểm tra tenant, còn job import dữ liệu tin hoàn toàn vào tenant ID trong file.
- API kiểm tra mức tiền mỗi request, nhưng hai request đồng thời vượt giới hạn tổng.
- Policy engine không khả dụng và proxy tự chuyển sang chế độ cho phép tất cả.
- Danh sách quyền mới đã có hiệu lực, nhưng cache cũ vẫn cho phép cập nhật tài nguyên.

Một design review hiệu quả phải trả lời: **mọi con đường dẫn đến tác động nhạy cảm đã đi qua kiểm soát phù hợp hay chưa?** Mục tiêu là tìm lỗi trên sơ đồ và hợp đồng trước khi lỗi được đưa vào production.

### Kết quả học tập

Sau bài này, người học có thể:

1. Viết chính xác bất biến bảo mật và nhận diện những "điểm tác động" cần bảo vệ.
2. Liệt kê đường vào trực tiếp, gián tiếp, bất đồng bộ, quản trị, dự phòng và xử lý lỗi.
3. Lập bản đồ đường đi qua ranh giới tin cậy và các điểm thực thi kiểm soát.
4. Sử dụng các câu hỏi phản chứng để tìm đường bỏ qua authentication, authorization, validation, quota và các kiểm soát khác.
5. Thiết kế kiểm thử âm tính, kiểm thử đồng thời và kiểm thử lỗi an toàn cho từng bypass giả định.
6. Ghi nhận bằng chứng review, mức rủi ro, điều kiện chấp nhận và trách nhiệm xử lý.

## 2. Ba thành phần của một đường bypass

Một giả thuyết bypass được diễn đạt bằng ba yếu tố:

1. **Tác động cần bảo vệ (protected effect):** đọc dữ liệu cá nhân, cấp quyền học, hoàn tiền, đổi MFA, xuất tệp hoặc xóa tài khoản.
2. **Kiểm soát bắt buộc (required control):** ai được làm gì, với tài nguyên nào, trong ngữ cảnh nào, cùng những điều kiện và nhật ký bắt buộc.
3. **Đường dẫn có thể tạo tác động (execution path):** HTTP, RPC, event handler, cronjob, bulk import, admin console, cache, batch hoặc thao tác trực tiếp lên database.

Ví dụ:

> **Bất biến:** Mỗi lần cấp quyền học trả phí phải đối chiếu một khoản thanh toán hợp lệ cho đúng đơn hàng, người học và tenant.  
> **Đường nghi ngờ:** Một event consumer nhận `enrollment.grant` từ topic có quyền ghi rộng và cập nhật bảng enrollment trực tiếp.  
> **Câu hỏi review:** Nếu consumer không kiểm tra nguồn phát và trạng thái thanh toán, một producer ít quyền có tạo được quyền học không?  
> **Kết luận cần kiểm chứng:** Kiểm soát nghiệp vụ phải có ở thao tác ghi hoặc ở một điểm thực thi không thể đi vòng, áp dụng cho cả luồng đồng bộ và bất đồng bộ.

Không nên dừng ở câu "đã có JWT" hay "đã có WAF". Cần chứng minh kiểm soát bảo vệ **tác động cụ thể** qua **mọi đường tạo tác động đó**.

## 3. Bắt đầu từ bất biến thay vì danh sách công cụ

Trước khi tìm bypass, mô tả điều hệ thống phải luôn bảo đảm, kể cả khi một thành phần bị lỗi hoặc bị chiếm.

| Bất biến | Nếu bị vi phạm | Phạm vi kiểm soát cần kiểm tra |
|---|---|---|
| Người dùng chỉ đọc dữ liệu mình sở hữu hoặc được chia sẻ | Lộ dữ liệu chéo người dùng/tenant | Mọi đường đọc, search, export, báo cáo và cache |
| Chỉ owner có quyền mới thay MFA | Chiếm đoạt tài khoản | API, recovery, hỗ trợ, admin, batch migration |
| Không cấp khóa học khi chưa đủ chứng cứ thanh toán | Chiếm quyền truy cập trả phí | API, webhook, queue, manual adjustment, job |
| Hoàn tiền cần quyền và hạn mức phù hợp | Mất tiền hoặc gian lận | API, worker, dashboard, ledger, nhiệm vụ nội bộ |
| Mọi cập nhật nhạy cảm phải có audit đáng tin | Không thể điều tra, che giấu hành vi | Các nhánh thành công, thất bại, retry và kênh quản trị |
| Bí mật không đi vào log/telemetry | Rò rỉ credential | Gateway, middleware, exception, DLQ, trace, analytics |
| Token đã thu hồi không cấp quyền sau giới hạn hiệu lực | Tiếp tục sử dụng quyền bị hủy | Gateway, backend, websocket, worker, cache |

Một bất biến tốt phải **kiểm chứng được**. Câu "hệ thống bảo mật cao" không có điều kiện kiểm thử cụ thể. Câu "mọi thao tác xóa tệp đều kiểm tra quyền xóa trên tệp và tenant ngay tại bước commit" có thể chuyển thành kịch bản kiểm thử.

### Bài tập nhỏ: xác định điểm tác động

Với chức năng "cập nhật điểm học viên", endpoint nào thực sự thay điểm? Có thể có nhiều điểm:

- `PATCH /grades/{id}` cho giáo viên.
- Job nhập CSV điểm hàng loạt.
- Giao diện quản trị điều chỉnh kết quả.
- Consumer của sự kiện `grades.recalculated`.
- Tác vụ khôi phục hoặc đồng bộ từ hệ thống khác.

Kiểm soát đặt ở một trang giao diện hoặc một route HTTP sẽ không tự bảo vệ những điểm còn lại.

## 4. Threat model: attacker có thể kiểm soát đường đi nào?

Design review phải nêu rõ khả năng attacker theo từng ranh giới; không được đồng nhất mọi đối tượng thành "người dùng ngoài Internet".

| Tác nhân | Khả năng giả định | Bypass đáng xem xét |
|---|---|---|
| Khách chưa đăng nhập | Gửi request công khai và chọn tham số | Endpoint không yêu cầu auth, route không bảo vệ |
| Người dùng hợp lệ ít quyền | Có session/token hợp lệ, đổi resource ID | BOLA/IDOR, quyền đối tượng, truy cập tenant khác |
| Client tích hợp được cấp API key | Gửi request theo giao thức và phạm vi khóa | Scope quá rộng, đường nội bộ tin key yếu |
| Workload bị chiếm | Có workload identity và quyền mạng thực tế | Di chuyển ngang, quyền service account quá rộng |
| Producer trong broker | Có quyền gửi một số event | Consumer tin mọi event của topic, thiếu kiểm tra event type |
| Nhân viên hỗ trợ | Có quyền thao tác và truy cập công cụ nội bộ | Hỗ trợ có thể sửa trạng thái mà bỏ xác minh chủ tài khoản |
| Operator/CI job | Có quyền triển khai, chạy migration hoặc chỉnh cấu hình | Bypass qua runbook, feature flag, rollback, policy drift |
| Attacker kiểm soát phụ thuộc | Gây lỗi DNS, timeout, dữ liệu bất thường | Fail-open, fallback sang nguồn không tin cậy |
| Attacker có thông điệp cũ | Gửi lại bản tin đã từng hợp lệ | Replay, duplicate side effect, trạng thái lỗi thời |

**Giới hạn review:** kiểm thử bypass chỉ thực hiện trong hệ thống và môi trường được phép. Trong design review, có thể xây dựng giả thuyết và test case bằng dữ liệu giả, không cần thử truy cập dữ liệu của người dùng thật.

### Những giả định cần ghi ra giấy

- Gateway là điểm vào duy nhất, hay còn cổng trực tiếp/ingress phụ?
- Chỉ một service có quyền ghi dữ liệu nghiệp vụ, hay có batch/admin/ETL?
- Header danh tính được tạo từ thành phần nào, có thể bị client giả không?
- Event có chữ ký hoặc quyền producer bị giới hạn theo loại sự kiện không?
- Cache quyền đã bị thu hồi được invalidation như thế nào?
- Khi policy/IdP/KMS không khả dụng, thao tác nào tiếp tục được cho phép?
- Có đường rollback hoặc emergency mode bỏ qua bước kiểm tra nào không?

Giả định nào chưa có bằng chứng cần được đánh dấu để kiểm chứng, thay vì tự xem như sự thật.

## 5. Vẽ attack surface theo luồng dữ liệu

Một sơ đồ service cấp cao chưa đủ. Nên có **Data Flow Diagram (DFD)** ghi các nguồn dữ liệu, trust boundary và những đường thay đổi trạng thái.

```mermaid
flowchart LR
    U["Người dùng"] --> G["API Gateway / PEP"]
    A["Ứng dụng đối tác"] --> G
    G --> E["Enrollment API"]
    P["Payment Provider"] --> W["Webhook Adapter"]
    W --> Q[("Message Broker")]
    Q --> C["Enrollment Consumer"]
    S["Support Console"] --> M["Manual Adjustment"]
    J["Scheduled Import Job"] --> M
    E --> DB[("Enrollment DB")]
    C --> DB
    M --> DB
    I["Identity / Policy"] -.-> G
    I -.-> E
    I -.-> C
    I -.-> M
```

Nhìn vào sơ đồ, endpoint ghi danh HTTP có thể kiểm tra quyền hoàn chỉnh, nhưng ba đường `Consumer`, `Manual Adjustment` và `Scheduled Import Job` cũng cập nhật cùng database. Đây là các đường cần review đặc biệt vì chúng có thể tránh các bộ lọc trên gateway.

### Tạo bảng đường đi

| Đường vào | Caller/nguồn | Điểm có thể tạo tác động | Điểm kiểm tra thực tế | Giả thuyết cần thử |
|---|---|---|---|---|
| Public HTTP | Người dùng đã đăng nhập | Enrollment API → DB | Gateway + API | Có route nào đi thẳng vào service? |
| Internal RPC | Service gọi service | Enrollment API → DB | mTLS + API | Có tin network hoặc service name thay quyền resource? |
| Webhook | Nhà cung cấp thanh toán | Adapter → queue → consumer → DB | Chữ ký webhook, consumer policy | Có thể giả loại sự kiện hoặc phát lại không? |
| Bulk import | Admin/ETL | Job → DB | Job IAM + validation | Có dùng chung invariant nghiệp vụ? |
| Support console | Nhân viên hỗ trợ | Admin API → DB | RBAC + xác minh quy trình | Có bỏ xác minh chủ tài khoản/dual approval? |
| Restore/migration | Operator | Script → DB | Runbook, IAM, audit | Có thay dữ liệu ngoài cơ chế kiểm soát? |

**Mẹo:** bắt đầu từ điểm ghi/đọc nhạy cảm trong database, storage, secret manager hoặc hệ thống ngoài, rồi lần ngược để tìm **tất cả caller**. Cách này giúp phát hiện những luồng mà sơ đồ happy path ban đầu không có.

## 6. Phương pháp tìm bypass có hệ thống

Một quy trình review lặp lại được gồm bảy bước:

1. **Chọn tác động nhạy cảm.** Ví dụ "chuyển trạng thái enrollment từ pending sang active".
2. **Viết bất biến.** Chỉ làm khi có payment được xác nhận và cùng tenant.
3. **Liệt kê mọi đường tới tác động.** Bao gồm API, event, cron, support, migration và quyền hạ tầng.
4. **Gắn control vào từng đường.** Nêu chính xác vị trí PEP, cách xác minh và nguồn dữ liệu được tin.
5. **Đặt giả thuyết phản chứng.** Nếu bỏ qua gateway? Nếu resource ID đổi? Nếu event trùng? Nếu cache cũ? Nếu hệ thống kiểm tra lỗi?
6. **Tạo bằng chứng.** Test, trace, cấu hình policy, unit/integration test, hoặc reviewer xác minh bằng code và điều kiện triển khai.
7. **Đánh giá và xử lý.** Xếp rủi ro theo tác động, khả năng khai thác và phạm vi ảnh hưởng; xác định owner và tiêu chí đóng.

Không phải mọi đường khác đều là bypass. Một đường quản trị có kiểm soát mạnh và quyền độc lập có thể hợp lệ. Điểm quyết định là đường đó có **bảo đảm tương ứng với tác động**, được mô tả và theo dõi hay không.

### Mẫu câu hỏi phản chứng

- Nếu bỏ hẳn UI nhưng vẫn gọi API thì sao?
- Nếu request đến từ service nội bộ bị chiếm thì sao?
- Nếu đường gọi không qua gateway thì sao?
- Nếu một header hoặc claim là dữ liệu do người gọi tự đặt thì sao?
- Nếu input hợp lệ nhưng resource thuộc tenant khác thì sao?
- Nếu một bản tin hợp lệ được gửi lại sau một giờ hoặc nhiều lần đồng thời thì sao?
- Nếu dependency kiểm tra bị lỗi, chậm hoặc trả dữ liệu không đầy đủ thì sao?
- Nếu chính sách thay đổi trong lúc giao dịch đang chạy thì sao?
- Nếu tính năng chạy ở chế độ dự phòng, migration hoặc break-glass thì sao?
- Nếu client và server diễn giải cùng payload khác nhau thì sao?

Các câu hỏi phải dẫn tới **điểm kiểm chứng cụ thể**, không chỉ là nhận xét chung "cần tăng bảo mật".

## 7. Bypass qua đường mạng, gateway và ingress thay thế

### Sai lầm: đặt mọi kiểm soát ở gateway

Gateway hữu ích để xác thực request, giới hạn tốc độ và chuẩn hóa header. Tuy nhiên, một kiến trúc có thể còn:

- Kubernetes Service/Pod IP có thể truy cập trực tiếp.
- Ingress phụ phục vụ admin, health, legacy mobile hoặc đối tác.
- Internal RPC hoặc gRPC server lắng nghe trên cổng khác.
- Job gọi thẳng dịch vụ qua DNS nội bộ.
- Message consumer thay đổi dữ liệu mà không qua gateway.

Nếu lớp bảo vệ chỉ tồn tại tại gateway, cần chứng minh mọi đường không đi qua gateway **không thể thực hiện tác động tương đương**, hoặc có kiểm soát độc lập tương xứng.

### Mẫu phòng vệ

- Giới hạn ingress bằng network policy, security group, firewall và service mesh.
- Tại service đích, kiểm tra workload principal, end-user actor khi cần, operation, tenant và resource.
- Chỉ tin identity header khi gateway có cơ chế ràng buộc context đáng tin và backend không nhận được giá trị giả mạo từ nguồn khác.
- Có rule deny mặc định cho cổng/endpoint không nằm trong hợp đồng.
- Kiểm thử gọi qua các đường thực tế: gateway, service DNS, job, ingress phụ và đường quản trị.

**Network allow không đồng nghĩa với authorization.** Một workload có thể kết nối đến service nhưng không có quyền gọi mọi method của service đó.

## 8. Bypass authentication và authorization

Đây là nhóm gây tác động lớn vì một bằng chứng hợp lệ cho hành động A có thể bị dùng cho hành động B.

### Những đường đi phổ biến

| Trường hợp | Giả thuyết bypass | Control mong đợi |
|---|---|---|
| API kiểm tra đã đăng nhập | Client có token hợp lệ nhưng thao tác trên đối tượng khác | Resource-level authorization |
| Chỉ kiểm tra role chung | Người dùng cùng role thuộc tenant khác | Tenant ownership và quan hệ truy cập |
| Tin `X-User-ID` từ gateway | Caller trực tiếp tự đặt header | Header sanitation và authenticated context |
| JWT chữ ký hợp lệ | Token có sai issuer/audience hoặc loại token | Xác minh issuer, audience, loại token, scope, exp/nbf |
| Workload mTLS hợp lệ | Service gọi method ngoài quyền | Policy trên principal + action + resource |
| Admin console có role hỗ trợ | Nhân viên thay MFA mà không xác minh chủ tài khoản | Quy trình recovery, step-up auth và phân quyền |
| Token bị thu hồi | Cache xác nhận cũ vẫn chấp nhận | Revocation/TTL phù hợp mức rủi ro |
| Service làm thay người dùng | Service dùng quyền riêng vượt quyền actor | Delegation ràng buộc, chống confused deputy |

### Ví dụ: đối chiếu đối tượng thực

Giả sử người dùng A có quyền xem một bài nộp của mình. API không được quyết định chỉ bằng claim `role=student`:

```typescript
// Minh họa một guard ở service đích; không phải mã ứng dụng hoàn chỉnh.
async function getSubmission(
  principal: VerifiedPrincipal,
  submissionId: string
): Promise<Submission> {
  const record = await submissions.findById(submissionId);
  if (!record) throw new NotFound();

  const permitted = await authorization.canReadSubmission({
    userId: principal.userId,
    tenantId: principal.tenantId,
    submissionOwnerId: record.studentId,
    resourceTenantId: record.tenantId,
    submissionId: record.id,
  });
  if (!permitted) throw new Forbidden();

  return selectSafeFields(record);
}
```

Trong hệ thống nhiều tenant, cần ràng buộc truy vấn và/hoặc kiểm soát truy cập dữ liệu để tránh đọc chéo tenant do lỗi điều kiện. Tùy chính sách riêng tư, có thể trả mã lỗi không làm lộ sự tồn tại của đối tượng ngoài quyền.

### Câu hỏi review

- Chính sách có được đánh giá **trên đối tượng thực trong DB** hay chỉ trên ID/header do caller đưa?
- Có route khác dùng lại hàm đọc dữ liệu nhưng quên gọi guard?
- Một service account có thể tạo request mang danh nghĩa bất kỳ người dùng nào không?
- Có logic authorization khác nhau giữa GET/list/search/export hoặc HTTP/RPC?
- Quyền có được kiểm tra lại sau thay đổi dữ liệu hoặc khi trạng thái giao dịch thay đổi không?

## 9. Bypass bằng thay đổi cách diễn giải input

Có những hệ thống bảo vệ request ở lớp A nhưng lớp B hiểu khác ý nghĩa của cùng dữ liệu.

### Ví dụ các điểm cần chuẩn hóa

- HTTP method: route `GET` và `POST` khác quyền; middleware không được tự cho phép method override chưa kiểm soát.
- Path: trailing slash, URL encoding, normalization và path parameter có thể được gateway/backend diễn giải khác nhau.
- Query: tham số trùng, cách kết hợp filter, phân trang và ID array.
- JSON: key trùng, số rất lớn, Unicode normalization, kiểu dữ liệu bất ngờ.
- Headers: chuẩn hóa tên, header nội bộ bị client tự đặt hoặc proxy nối giá trị.
- Content type: cùng route nhận JSON, form, multipart hoặc gRPC metadata với quy tắc parse không đồng nhất.
- Schema version: consumer cũ có thể bỏ qua trường mới hoặc gán mặc định làm thay đổi ý nghĩa bảo mật.
- Upload/import: trường xác thực trên API chính bị bỏ qua trong tệp batch hoặc schema CSV.

### Mẫu phòng vệ

Cần định nghĩa **một hợp đồng parse và canonicalization**, kiểm tra ở lớp nhận request và bảo đảm những trường quyết định quyền được diễn giải thống nhất tới bước thực thi. Nếu có request signing, phần được ký phải bao gồm mọi trường có thể làm thay đổi hành động và đối tượng.

Ví dụ: gateway kiểm tra đường `/tenants/school-a/records/27`, nhưng service lấy tenant từ một query string riêng. Nếu hai lớp sử dụng tenant khác nhau, attacker có thể giữ route được cho phép trong khi dữ liệu đích nằm ở tenant khác. Cách sửa là dùng một verified context và đối chiếu tenant với bản ghi thực.

## 10. Bypass qua message broker, event và xử lý bất đồng bộ

Message broker không tự chứng minh message đến từ thành phần được phép tạo tác động. Cần phân biệt **quyền gửi vào topic** với **quyền thực hiện nghiệp vụ**.

### Các đường kiểm soát bị bỏ qua

- Webhook adapter xác minh chữ ký nhưng event được ghi vào queue không chứa context đã xác thực.
- Một producer ít quyền có thể phát `payment.settled` vào topic chung.
- Consumer chỉ kiểm tra tên event rồi cấp quyền học.
- Dead-letter queue cho phép người vận hành chỉnh payload, phát lại nhưng bỏ kiểm tra chữ ký.
- Cùng event hợp lệ được xử lý hai lần vì consumer crash trước ACK.
- Event đến sai thứ tự khiến trạng thái cũ ghi đè trạng thái đã bị hủy.

### Thiết kế giảm bypass

```mermaid
sequenceDiagram
    participant P as Payment provider
    participant G as Webhook gateway
    participant Q as Event broker
    participant C as Enrollment consumer
    participant D as Enrollment + Payment DB
    P->>G: Signed payment event
    G->>G: Verify signature + identity + freshness
    alt Invalid
      G-->>P: Reject / safe retry response
    else Valid
      G->>Q: Authenticated event envelope
      Q->>C: Deliver event
      C->>C: Verify producer authority + schema
      C->>D: Check tenant, order, payment state
      D-->>C: State + owner
      C->>D: Atomic dedupe + grant or no-op
      C-->>Q: ACK after safe processing
    end
```

Trong thiết kế này, nếu gateway chuyển thông điệp sang envelope nội bộ, cần ràng buộc bằng chữ ký/MAC hoặc bằng chứng transport và ACL đáng tin, cùng định nghĩa ai được tạo event nào. Signature của gateway không đồng nghĩa chứng minh một khoản thanh toán đã quyết toán; consumer phải kiểm tra trạng thái nghiệp vụ khi cần.

### Câu hỏi review quan trọng

Nếu một đường HTTP bị khóa, liệu việc gửi message trực tiếp vào queue có tạo cùng tác động không? Nếu có, kiểm soát ở consumer và broker phải tương đương về quyền, nguồn gửi, tính toàn vẹn, replay và quy tắc nghiệp vụ.

## 11. Bypass qua tác vụ nội bộ, import, migration và support

Các đường vận hành thường được cấp quyền cao để xử lý khẩn cấp. Điều này tạo nguy cơ "đường tắt" lâu dài.

| Đường | Rủi ro | Câu hỏi đánh giá |
|---|---|---|
| Admin portal | Admin role quá rộng | Có phân biệt xem, sửa, phê duyệt, hoàn tiền và thay MFA? |
| Support workflow | Có thể bỏ xác minh người dùng | Có evidence, step-up, phê duyệt độc lập và audit? |
| Bulk import | Dữ liệu vào vượt rule API | Có validate từng dòng và áp dụng cùng business invariant? |
| ETL/sync | Nguồn dữ liệu ngoài được tin mặc định | Provenance, mapping tenant, conflict resolution và quyền ghi? |
| One-off script | Truy cập DB trực tiếp | Có review, change record, danh tính ngắn hạn, rollback và audit? |
| Migration schema/data | Ràng buộc DB bị tắt tạm thời | Có giữ bất biến tài chính/authorization khi chuyển đổi? |
| Break-glass | Bỏ kiểm soát trong sự cố | Có phạm vi, thời hạn, owner, giám sát và review hậu sự cố? |

**Không mặc định mọi thao tác quản trị đều nguy hiểm hoặc trái phép.** Một luồng khẩn cấp có thể hợp lệ nếu được thiết kế với kiểm soát bổ sung thích hợp. Bypass tồn tại khi thao tác nhạy cảm đạt được mà **không cần bằng chứng/quyền đã quy định**, hoặc đường đặc biệt có thể bị sử dụng vượt phạm vi.

Các đường dữ liệu nội bộ có thể bảo vệ bằng transaction, stored procedures, policy theo tài nguyên, Row-Level Security khi phù hợp, phân quyền DB tách biệt và audit. Những lớp này không thay thế bảo vệ ở API, nhưng giảm khả năng một luồng bỏ sót kiểm soát tạo ra hậu quả lớn.

## 12. Bypass do cache, phiên cũ và trạng thái không đồng bộ

Trong hệ thống phân tán, các lớp có thể quan sát trạng thái quyền ở những thời điểm khác nhau:

- Gateway có cache quyết định `ALLOW` theo user.
- Service đích đã thu hồi quyền user đối với resource.
- Worker tiêu thụ event thay quyền trễ.
- Session hoặc access token còn hạn, chứa scope cũ.
- CDN hoặc ứng dụng cache dữ liệu riêng đã hiển thị từ trước.

### Những lỗi thiết kế cần tránh

1. **Cache key không đủ ngữ cảnh:** lưu theo user ID nhưng không lưu action/resource/tenant dẫn đến tái sử dụng quyết định cho đối tượng khác.
2. **TTL quá dài với thao tác nhạy cảm:** sau khi thu hồi quyền vẫn cho phép hoàn tiền/xuất dữ liệu.
3. **Invalidation không đến mọi instance:** một node vẫn dùng policy cũ.
4. **Fail-open khi PDP lỗi:** nếu không truy vấn được quyền, trả ALLOW để giữ availability.
5. **TOCTOU:** quyền hợp lệ khi kiểm tra, bị thu hồi hoặc trạng thái tài nguyên thay đổi trước khi commit.
6. **Không phân biệt cache nội dung với cache quyền:** trả dữ liệu riêng tư từ cache dùng chung cho người khác.

### Cách kiểm soát

- Khóa cache quyết định theo principal, action, resource, tenant, context, policy version và thời hạn liên quan.
- Quy định hiệu lực thu hồi tối đa theo loại hành động; các tác vụ quan trọng có thể cần kiểm tra gần thời gian thực.
- Dùng transaction hoặc cập nhật có điều kiện với những invariant phải đúng tại thời điểm ghi.
- Phân biệt lệnh đọc công khai có thể dùng cache đã duyệt với lệnh thay quyền hoặc chuyển tiền cần kiểm tra mạnh.
- Kiểm tra trạng thái sau rollout, đổi chính sách, key rotation, worker lag và failover.

## 13. Bypass bằng nhiều request, race condition và trạng thái trung gian

Một kiểm soát đúng với **một request riêng lẻ** có thể bị vượt qua khi nhiều request xử lý đồng thời hoặc khi nghiệp vụ gồm nhiều bước.

### Ví dụ hạn mức có race

Giả sử chính sách "mỗi đơn hàng chỉ được hoàn tiền tối đa một lần". Hai worker cùng đọc `refunded=false` trước khi một worker cập nhật; nếu chỉ kiểm tra rồi ghi tách rời, cả hai có thể phát lệnh hoàn tiền.

Mẫu kiểm soát:

```sql
UPDATE payments
SET refund_state = 'requested',
    version = version + 1
WHERE id = :payment_id
  AND refund_state = 'eligible'
  AND version = :expected_version
RETURNING id;
```

Trong ví dụ, chỉ một update có thể thắng trên cùng version/trạng thái theo semantics của DB và transaction. Các bước gọi hệ thống thanh toán ngoài cần dùng **idempotency key**, outbox hoặc điều phối giao dịch phù hợp; SQL trên **không** tự bảo đảm bên ngoài chỉ hoàn tiền một lần.

### Câu hỏi review trạng thái

- Có hai đường đồng thời tạo cùng quyền/side effect không?
- Có điểm "đã xác minh" nhưng chưa commit mà request khác có thể chen vào không?
- Một sự kiện đến muộn có thể đưa tài nguyên từ trạng thái hạn chế trở lại trạng thái cho phép không?
- Retry có dùng cùng idempotency key hay tạo một yêu cầu mới?
- Khi một bước thất bại, hệ thống có để lại credential/permission đã cấp mà không ghi nhận?
- Khi rollback có tự mở lại quyền hoặc khóa đã thu hồi không?

Một bypass có thể xuất hiện do **thứ tự thao tác**, dù tất cả bước kiểm tra đều có trong mã nguồn.

## 14. Bypass do lỗi phụ thuộc và chế độ dự phòng

Security control có thể phụ thuộc Identity Provider, Policy Decision Point, KMS, database, message verifier, risk engine hoặc service kiểm toán. Lỗi mạng/timeout có thể làm cơ chế chuyển sang nhánh bất ngờ.

| Tình huống | Nhánh xử lý nguy hiểm | Thiết kế an toàn |
|---|---|---|
| PDP timeout | `catch { return ALLOW }` | DENY thao tác chưa xác minh; cache có ngữ cảnh/TTL theo policy nếu phù hợp |
| Identity provider lỗi | Cho phép truy cập không cần session | Chỉ tiếp tục phiên đã được xác minh trong giới hạn chính sách |
| KMS không giải mã được | Bỏ bước kiểm tra chữ ký/MAC | Từ chối thông điệp mới hoặc dùng khóa cache đã bảo vệ theo chính sách |
| Audit service lỗi | Bỏ hoàn toàn ghi nhận thao tác nhạy cảm | Thiết kế outbox/log bền vững và quyết định rõ hành vi theo mức rủi ro |
| Rate limiter lỗi | Giới hạn trở thành không giới hạn | Cơ chế giới hạn dự phòng và ngưỡng cứng tại ingress/backend |
| Policy mới chưa cập nhật đủ node | Một số node chấp nhận quyền cũ | Rollout có version, readiness, fail-safe và kiểm thử sau thay đổi |
| Config parse lỗi | Dùng cấu hình `allow-all` mặc định | Validate config tại startup, fail startup hoặc vô hiệu operation rủi ro |
| Health/debug mode | Mở endpoint không xác thực để "chữa cháy" | Tách quyền và kênh quản trị có giám sát |

**Fail securely** không đồng nghĩa luôn dừng toàn bộ dịch vụ. Một cơ chế dự phòng có thể chấp nhận chứng cứ đã được xác minh và còn hiệu lực trong khoảng thời gian được phê duyệt. Nhưng nó không được tạo ra **quyền mới** chỉ vì chưa lấy được kết quả xác minh.

## 15. Đối chiếu control tại mọi điểm thực thi

Một cách review hữu ích là lập **control coverage matrix**. Mỗi hàng là một đường tới tác động; mỗi cột là một kiểm soát bắt buộc.

| Đường tạo `enrollment.active` | Xác thực nguồn | Quyền tenant/resource | Kiểm tra thanh toán | Chống lặp | Audit |
|---|---|---|---|---|---|
| HTTP enrollment API | Gateway + service | Service PEP | Service/DB | Transaction | Outbox |
| Payment webhook → consumer | Chữ ký webhook + event identity | Consumer policy | DB/payment ledger | Inbox/dedupe | Event log |
| Admin adjustment | Admin MFA/step-up | RBAC + phê duyệt | Lý do ngoại lệ được duyệt | Idempotent command | Audit có kiểm soát |
| Bulk import | Workload identity | Mapping và quyền theo tenant | Validation mỗi record | Unique constraint | Job audit |
| Restore/migration | Operator identity | Change approval, quyền giới hạn | Reconciliation khi cần | Có thể chạy lại an toàn | Change record |

Đây là **ma trận mẫu**, chưa chứng minh các kiểm soát đã triển khai. Reviewer cần thay từng ô bằng **vị trí thực thi cụ thể**, liên kết bằng chứng và người phụ trách. Ô trống hoặc "tin nội bộ" là dấu hiệu cần điều tra.

### Tiêu chí của một ô "đã kiểm soát"

- Có thành phần thực sự thi hành điều kiện, không chỉ mô tả bằng tài liệu.
- Input quyết định được lấy từ nguồn đủ tin cậy.
- Kiểm soát áp dụng ở đúng bước trước khi side effect xảy ra.
- Có test tích cực và tiêu cực qua đường tương ứng.
- Khi dependency kiểm soát gặp lỗi, hành vi đã được định nghĩa và kiểm thử.
- Có owner và quy trình cập nhật khi kiến trúc thay đổi.

## 16. Ví dụ code: gom kiểm soát về biên ghi nghiệp vụ

Ví dụ minh họa một command handler dùng chung cho HTTP và event consumer, giúp tránh việc hai đường dùng hai bản sao của business invariant.

```typescript
type VerifiedActor = {
  principalId: string;
  kind: "user" | "workload" | "admin";
  tenantId: string;
  scopes: ReadonlySet<string>;
};

type ActivateEnrollment = {
  enrollmentId: string;
  paymentId: string;
  idempotencyKey: string;
};

// Pseudocode: caller context phải được tạo bởi middleware/consumer
// sau khi xác minh token, mTLS, chữ ký sự kiện và nguồn tin cậy.
async function activateEnrollment(
  actor: VerifiedActor,
  command: ActivateEnrollment,
): Promise<void> {
  if (!actor.scopes.has("enrollment:activate")) {
    throw new Forbidden();
  }

  await db.transaction(async (tx) => {
    const enrollment = await tx.lockEnrollment(command.enrollmentId);
    if (!enrollment || enrollment.tenantId !== actor.tenantId) {
      throw new Forbidden();
    }

    const sourceAllowed = await policy.canActivateEnrollment({
      principalId: actor.principalId,
      principalKind: actor.kind,
      enrollment,
      action: "enrollment:activate",
    });
    if (!sourceAllowed) throw new Forbidden();

    const paid = await tx.hasSettledPayment({
      paymentId: command.paymentId,
      enrollmentId: enrollment.id,
      tenantId: enrollment.tenantId,
    });
    if (!paid) throw new InvalidState();

    const firstExecution = await tx.reserveIdempotencyKey({
      scope: "enrollment:activate",
      actorId: actor.principalId,
      commandKey: command.idempotencyKey,
      requestDigest: digestCanonicalCommand(command),
    });
    if (!firstExecution) return; // chỉ sau kiểm tra payload match

    await tx.activateEnrollmentIfPending(enrollment.id);
    await tx.enqueueOutboxEvent({
      type: "enrollment.activated",
      enrollmentId: enrollment.id,
    });
  });
}
```

Đoạn mã **không phải thư viện đầy đủ**: `reserveIdempotencyKey` phải phân biệt đã hoàn tất, đang xử lý và ID trùng với payload khác; transaction cần đảm bảo hiệu ứng nghiệp vụ nguyên tử. Tùy threat model, cần policy được đánh giá nhất quán với trạng thái tài nguyên và cách cấp actor identity phù hợp từng đường.

Điểm thiết kế là: HTTP handler hoặc event consumer chỉ chuyển **ngữ cảnh đã xác minh**, còn invariant quan trọng được thực hiện ở cùng lớp nghiệp vụ/giao dịch. Vẫn phải có kiểm soát riêng tại ingress, broker và gateway để bảo vệ ranh giới ban đầu.

### Khi nào không thể gom vào một hàm?

Có thể có giao dịch quản trị cần phê duyệt khác API thường. Khi ấy, thiết kế một command/hành động riêng với **bất biến và quyền ngoại lệ được định nghĩa**, sử dụng cùng kiểm tra an toàn ở lớp dữ liệu, và có audit, giới hạn thời gian và người chịu trách nhiệm. Không tạo cờ `skipAuthorization=true` được truyền từ caller.

## 17. Kiểm tra đường bypass bằng attack graph đơn giản

Có thể dùng **attack graph** để hỏi liệu một đối tượng ít quyền có đường đi tới tài sản nhạy cảm mà không phải đi qua các điều kiện bắt buộc.

```mermaid
flowchart TD
    A["Caller ít quyền"] --> B{"Đi vào qua đâu?"}
    B --> H["HTTP Gateway"]
    B --> Q["Message Queue"]
    B --> J["Batch/Support"]
    H --> P1["PEP: authn + authz"]
    Q --> P2["Consumer proof + authz"]
    J --> P3["Privileged workflow approval"]
    P1 --> D{"Domain invariant"}
    P2 --> D
    P3 --> D
    D -->|Pass| S["Commit side effect"]
    D -->|Fail| R["Reject + audit"]
```

Mỗi nhánh đến `S` phải có một chuỗi kiểm soát hợp lệ. Nếu một đường từ `Caller ít quyền` đến `Commit side effect` không đi qua bất cứ nút quyền/nghiệp vụ nào, đó là giả thuyết bypass cần xử lý.

### Dùng giả thuyết thay cho "tấn công thử"

Trong design review, người tham gia có thể viết:

> Nếu service `reporting` có quyền `INSERT` trực tiếp vào bảng enrollment, có thể bỏ qua kiểm tra thanh toán tại Enrollment API. Cần xác minh quyền DB của `reporting` và thử nghiệm trong môi trường test rằng lệnh cập nhật bị từ chối.

Đây là một phát hiện có thể hành động được: nêu **nguồn**, **đường đi**, **tác động**, **kiểm soát bị bỏ qua** và **cách xác nhận**, không cần khai thác production.

## 18. Thiết kế test case để chứng minh đường bị chặn

### Ma trận kiểm thử âm tính

| Kiểm thử | Điều kiện | Kết quả mong đợi |
|---|---|---|
| Không có authentication | Gọi protected endpoint không token | DENY, không có side effect |
| Sai audience | Token hợp lệ cho service khác | DENY |
| Khác tenant | Principal tenant A truy cập resource tenant B | DENY từ service/data layer |
| Đúng workload, sai operation | Workload chỉ được đọc thử lệnh ghi | DENY |
| Bypass gateway | Đường nội bộ tới backend | Bị chặn ở mạng/PEP, hoặc backend vẫn thực thi đủ control |
| Event producer sai quyền | Producer ít quyền phát event nhạy cảm | Không được chấp nhận tạo side effect |
| Replay message | Cùng event ID/body hai lần | Tác động thực hiện tối đa một lần |
| ID trùng, body đổi | Payload khác dùng lại cùng idempotency key | DENY hoặc conflict, có audit |
| Bulk import sai quyền | Record thuộc tenant khác được đưa vào batch | Record bị từ chối, không ghi chéo tenant |
| Support bypass | Nhân viên thiếu phê duyệt thay MFA | DENY |
| Policy timeout | PDP không phản hồi | Không tự cấp quyền mới |
| Cache quyền lỗi thời | Thu hồi quyền, rồi gọi tác vụ nhạy cảm | Tuân hiệu lực thu hồi theo policy |
| Hai request đồng thời | Cùng order được kích hoạt/hoàn tiền | Không vượt invariant nghiệp vụ |
| Rollback/break-glass | Cờ vận hành bật trong môi trường test | Không trở thành đường không kiểm toán, không vô hạn |
| Parser mismatch | Key trùng, method/path biến thể | Bị từ chối hoặc diễn giải nhất quán |
| Debug endpoint | Gọi cổng phụ không qua PEP chính | Không đạt tác động nhạy cảm |

**Không đủ nếu chỉ kiểm tra status HTTP 403.** Cần xác minh trạng thái database, message outbox, tác vụ nền, cache và downstream effect không thay đổi. Một API có thể trả lỗi nhưng đã ghi dữ liệu trước khi phát hiện vi phạm.

### Test contract qua nhiều điểm vào

Cùng một bất biến có thể được kiểm tra bằng bộ test chạy qua HTTP, RPC, event, admin và import. Phần test dùng dữ liệu giả và quyền tối thiểu; với operation nhạy cảm, ghi nhận trạng thái trước/sau để thấy kết quả thật.

### Fault injection hợp lý

Trong môi trường được phép, mô phỏng:

- Identity/PDP/KMS/DB mất kết nối.
- Response từ service quyền đến muộn hoặc có version cũ.
- Hai request cạnh tranh transaction.
- Event bị gửi lại, đảo thứ tự, chuyển DLQ.
- Pod khởi động thiếu sidecar hoặc policy mới triển khai một phần.
- Log/audit queue tạm ngừng xử lý.

Mục tiêu là chứng minh **bất biến không bị phá khi lỗi**, đồng thời đo tác động lên người dùng hợp pháp.

## 19. Ghi phát hiện để đội phát triển xử lý được

Một review tốt cần tránh nhận xét chung kiểu "có thể bypass" mà không có điều kiện kiểm chứng.

### Mẫu finding

| Trường | Nội dung |
|---|---|
| ID | `DR-005-01` |
| Tác động | Tạo enrollment.active khi chưa có thanh toán được xác nhận |
| Bất biến | Cấp quyền học cần payment đã quyết toán, đúng tenant/order |
| Đường bypass giả định | Consumer nhận event từ topic rộng và ghi DB trực tiếp |
| Trust boundary | Producer → broker → consumer → DB |
| Control hiện có | Signature chỉ ở webhook gateway; chưa xác nhận producer của event nội bộ |
| Bằng chứng cần thu | ACL topic, code consumer, quyền DB, test event producer không có quyền |
| Tác động nếu đúng | Cấp quyền học trái phép trên nhiều tài khoản |
| Phương án khắc phục | Xác thực producer, policy theo event type, kiểm tra domain invariant tại transaction |
| Owner/điều kiện đóng | Đội Enrollment; test producer ít quyền phải DENY và DB không đổi |

Mức độ ưu tiên phụ thuộc **khả năng đi tới đường bypass**, mức quyền attacker cần có và hậu quả nghiệp vụ. Một đường chỉ operator production mới có thể sử dụng vẫn cần kiểm soát, nhưng cách ưu tiên khác với endpoint công khai không xác thực.

### Bằng chứng có thể cung cấp

- Link code/kiến trúc, tên điểm thực thi cụ thể.
- Cấu hình ingress, IAM, broker ACL, NetworkPolicy hoặc admission.
- Mô tả test, kết quả trước/sau và phiên bản build đã kiểm tra.
- Policy version và các quyết định `ALLOW`/`DENY` liên quan.
- Quyết định chấp nhận rủi ro/ngoại lệ có người phê duyệt và ngày hết hạn.

Không đưa token, mật khẩu, private key, dữ liệu người dùng thật hoặc exploit payload nhạy cảm vào ticket.

## 20. Bẫy khi sửa bypass

Tìm ra một đường đi vòng mới chỉ là đầu. Cách sửa có thể tạo rủi ro mới.

### Sửa tại một route, bỏ sót route tương đương

Nếu vá `POST /grant` nhưng để nguyên `POST /bulk-grant`, bất biến vẫn có thể bị phá. Cần rà soát **tác động đích** và mọi caller, không chỉ URL đã được báo cáo.

### Thêm kiểm soát ở lớp không có đủ ngữ cảnh

Gateway có thể kiểm tra token nhưng không biết resource đã đổi owner. Với quyền theo đối tượng, service hoặc data layer phải đánh giá trên trạng thái thật.

### Đặt rule quá rộng

Ví dụ chặn toàn bộ traffic giữa hai namespace có thể làm hỏng identity, metrics hoặc job nghiệp vụ cần thiết. Phòng vệ cần chính sách tối thiểu **có bằng chứng luồng hợp lệ**; kiểm thử cả ca ALLOW và DENY.

### Tạo bypass vận hành để sửa sự cố

Cờ `disableAuth` hoặc `allowAllOnError` thường được thêm "tạm thời". Nên thay bằng quy trình break-glass có danh tính mạnh, quyền chính xác, thời hạn, audit và tự đóng; không dùng một biến môi trường bất kỳ bật tắt từ xa.

### Tin một tín hiệu yếu thành một kiểm soát mạnh

X-Forwarded-For, IP nội bộ, tên pod, một JWT đã giải mã nhưng chưa verify, hoặc chữ ký từ bất kỳ public key nào đều không chứng minh đầy đủ thẩm quyền thực hiện tác động. Chính sách phải ràng buộc **nguồn đáng tin** với **quyền cụ thể**.

### Viết test phản chiếu chính implementation

Một test chỉ assert hàm `checkPermission` được gọi không chứng minh không có bypass ở đường khác. Test cần đặt request qua **đường vào thật**, đo side effect, thử sai tenant, sai quyền và lỗi phụ thuộc.

## 21. Thực hành: design review nền tảng học trực tuyến

### Bối cảnh

Ứng dụng học trực tuyến có người học, giảng viên, quản trị viên trường và đối tác thanh toán. Dịch vụ `enrollment` quản lý quyền truy cập khóa học. Để chuyển trạng thái sang `active`, người học phải thanh toán đúng order, hoặc quản trị viên được ủy quyền phải có phê duyệt ngoại lệ.

Thiết kế đề xuất:

1. Frontend gọi gateway, gateway xác minh JWT và rate limit.
2. `Enrollment API` kiểm tra scope `enrollment:write` rồi ghi bản ghi.
3. Provider gửi webhook đến `payments-webhook`, adapter gửi event vào topic `events`.
4. `Enrollment Consumer` nhận `payment.succeeded` rồi cập nhật enrollment.
5. Support console có nút "Grant Access" và gọi internal admin endpoint.
6. Cronjob đồng bộ dữ liệu học viên vào DB từ file CSV.
7. Khi PDP không trả lời, gateway dùng cache ALLOW trong thời gian dài không ràng buộc resource.

### Nhiệm vụ

1. Viết **hai bất biến** cho cấp quyền học và thay quyền quản trị.
2. Vẽ DFD gồm mọi đường đến trạng thái `enrollment.active` và đánh dấu trust boundary.
3. Lập bảng kiểm soát cho HTTP API, webhook, consumer, support, CSV import và DB.
4. Phân tích khả năng bypass khi producer ít quyền viết topic `events`.
5. Chỉ ra nguy cơ khi `enrollment:write` không đi kèm kiểm tra tenant và bản ghi order.
6. Thiết kế cách xử lý khi PDP chậm/lỗi mà không tự cấp quyền mới.
7. Đề xuất cách xử lý request đồng thời và event trùng.
8. Viết ít nhất sáu test âm tính: sai tenant, sai sender, token sai audience, batch import trái quyền, policy timeout, race.
9. Đưa ra tiêu chí chấp nhận trước khi release và thông tin cần lưu trong ticket review.

### Hướng giải tham khảo

- **Bất biến:** Không tạo `enrollment.active` nếu không có payment hợp lệ gắn đúng order/tenant hoặc ngoại lệ đã được phê duyệt theo quy trình; mọi thay đổi phải có audit.
- **Đường HTTP:** xác minh JWT tại gateway và service, kiểm tra scope, tenant, ownership, payment state và atomic update.
- **Đường webhook:** xác minh chữ ký/thời gian/event ID; chỉ phát event nội bộ bằng identity được phép.
- **Đường consumer:** xác minh producer và quyền event type, kiểm tra order/payment với nguồn thẩm quyền, dùng inbox/dedupe và business transaction.
- **Đường hỗ trợ:** admin có role phù hợp, step-up/approval cho ca đặc biệt, audit và không dùng đường bỏ qua mọi control.
- **Đường import:** xác thực job identity, validate bản ghi, ràng buộc tenant và chạy cùng invariant nghiệp vụ.
- **Đường dữ liệu:** thu hẹp quyền ghi trực tiếp DB, transaction cập nhật có điều kiện và constraint phù hợp.
- **Khi PDP lỗi:** không cấp quyền mới do thiếu dữ liệu; dùng quyết định cache đã được xác minh đúng ngữ cảnh/hạn dùng nếu policy cho phép, đặc biệt thận trọng với tác vụ nhạy cảm.

### Thảo luận nâng cao

Nếu một admin thực sự cần mở quyền học miễn phí cho chương trình học bổng, có thể thiết kế **hành động khác** là `grant-scholarship-enrollment` với quyền, lý do, hạn mức và phê duyệt riêng. Nó không cần giả tạo một payment đã quyết toán và cũng không nên đi qua cờ "bỏ kiểm tra thanh toán" trên luồng thông thường. Đây là cách giảm nguy cơ biến ngoại lệ nghiệp vụ thành bypass không kiểm soát.

## 22. Checklist thực hiện review bypass control

- [ ] Đã xác định tác động nhạy cảm và viết bất biến có thể kiểm thử.
- [ ] Có bản đồ mọi đường vào và đường tới side effect, kể cả RPC, broker, job và admin.
- [ ] Đã xác định trust boundary và nguồn của identity/tenant/resource context.
- [ ] Đã liệt kê cách attacker ít quyền có thể chọn đường khác, input khác hoặc thứ tự khác.
- [ ] Có PEP tại mọi đường cần kiểm soát; không dựa duy nhất vào UI/gateway.
- [ ] Kiểm tra authentication tách biệt với authorization theo action và resource.
- [ ] Có cơ chế giảm scope và ngăn service/workload bị chiếm dùng quyền quá rộng.
- [ ] Data access/import/export/search/cache áp dụng kiểm tra tenant và object ownership phù hợp.
- [ ] Message consumer xác minh nguồn phát, event type, freshness và invariant nghiệp vụ.
- [ ] Có kiểm soát replay, concurrency, idempotency và trạng thái trung gian.
- [ ] Mọi nhánh lỗi/timeout/cache/rollback/break-glass có hành vi an toàn được định nghĩa.
- [ ] Không cho phép client tự khai metadata đặc quyền mà không có bằng chứng xác thực.
- [ ] Đã kiểm thử bypass qua ingress khác, route phụ, event, batch và quyền DB.
- [ ] Đã xác minh từ chối có nghĩa là **không xảy ra side effect**, không chỉ mã HTTP.
- [ ] Các finding có bằng chứng, owner, mức độ, phương án sửa và test điều kiện đóng.
- [ ] Control sau sửa được triển khai đồng nhất trên các instance và có telemetry phù hợp.

## 23. Ghi nhớ

**Tìm đường bypass control** trong design review là đi ngược từ **tác động cần bảo vệ** để tìm mọi đường mà một caller có thể dùng nhằm đạt tác động đó, rồi đối chiếu kiểm soát trên từng đường. Điểm khó không phải liệt kê thật nhiều sản phẩm bảo mật, mà là chứng minh đúng danh tính, đúng quyền, đúng dữ liệu và đúng thời điểm ở **mọi điểm thực thi**.

Một kiến trúc đáng tin phải chống được đường thay thế (API phụ, queue, import, admin), trạng thái bất thường (cache cũ, event trùng, race), lỗi phụ thuộc (PDP/KMS/identity timeout) và việc một thành phần bị chiếm. Chỉ khi bất biến còn đúng trong cả luồng thông thường lẫn luồng lỗi, kiểm soát mới thực sự bảo vệ hệ thống trước bypass.
