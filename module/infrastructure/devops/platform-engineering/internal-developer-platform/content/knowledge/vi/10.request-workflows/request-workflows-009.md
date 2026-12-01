# Truy vết người yêu cầu, người phê duyệt và hệ thống thực thi

## Một thay đổi cần có nguồn gốc rõ ràng

Trong Internal Developer Platform (IDP), một yêu cầu tự phục vụ có thể được khởi tạo bởi lập trình viên, trưởng nhóm hoặc một pipeline. Yêu cầu có thể cần người khác phê duyệt trước khi hệ thống cấp tài nguyên, thay đổi cấu hình production hoặc triển khai phiên bản. Sau khi được chấp thuận, workflow thường chạy bằng một workload identity hoặc service account để gọi API hạ tầng.

Khi mọi việc diễn ra đúng, người dùng chỉ cần biết tài nguyên đã sẵn sàng. Khi có sự cố, kiểm toán hoặc tranh chấp, tổ chức cần trả lời được những câu hỏi cụ thể:

- Ai hoặc hệ thống nào đã khởi tạo yêu cầu?
- Yêu cầu được tạo thay mặt nhóm hoặc chủ sở hữu nào?
- Ai đã xem xét và phê duyệt? Họ quyết định dựa trên thông tin nào?
- Chính sách và phiên bản quy tắc nào được áp dụng tại thời điểm phê duyệt?
- Hệ thống nào đã thực thi từng bước và sử dụng danh tính nào?
- Tài nguyên nào đã bị thay đổi, vào thời điểm nào và kết quả ra sao?
- Có retry, ủy quyền, hủy hoặc thao tác thủ công nào xảy ra trong quá trình thực hiện không?

Khả năng trả lời các câu hỏi này phụ thuộc vào việc lưu và liên kết đúng danh tính, quyết định và sự kiện trong suốt vòng đời request. Một dòng log ghi “provision thành công” hoặc một trường `createdBy` duy nhất không đủ để mô tả toàn bộ chuỗi trách nhiệm.

## Phân biệt người yêu cầu, người sở hữu, người phê duyệt và hệ thống thực thi

Một workflow có thể liên quan tới nhiều chủ thể. Các vai trò cần được mô hình hóa riêng để tránh nhầm lẫn:

| Vai trò | Ý nghĩa | Ví dụ |
|---|---|---|
| Requester | Danh tính khởi tạo request | Lập trình viên gửi yêu cầu tạo môi trường production |
| Beneficiary hoặc owner | Nhóm hoặc dịch vụ nhận lợi ích và chịu trách nhiệm về tài nguyên | `team-commerce` sở hữu `orders-api` |
| Approver | Người có thẩm quyền xem xét và ra quyết định | Trưởng nhóm hoặc người trực vận hành được phân quyền |
| Policy authority | Bộ quy tắc hoặc thành phần quyết định điều kiện được phép | Policy engine đánh giá quota và production guardrail |
| Executor | Workload hoặc service identity thực hiện thao tác kỹ thuật | Worker gọi API cloud để tạo database |
| Operator hoặc responder | Người can thiệp khi workflow cần xử lý thủ công | Kỹ sư nền tảng khắc phục bước cấp phát bị lỗi |

Một người có thể giữ nhiều vai trò trong những ngữ cảnh khác nhau, nhưng hệ thống cần ghi nhận vai trò của họ trong từng sự kiện. Người yêu cầu không mặc nhiên là người sở hữu tài nguyên. Người phê duyệt không phải là danh tính thực thi. Executor có thể tạo tài nguyên nhưng không phải chủ thể đã quyết định yêu cầu đó có được phép hay không.

Ví dụ, một lập trình viên thuộc `team-commerce` yêu cầu cấp database production cho `orders-api`. Trưởng nhóm phê duyệt nhu cầu. Policy engine xác minh quota và vùng. Worker của Platform dùng service identity để tạo database và ghi secret reference. Bản ghi audit cần cho biết cả bốn chủ thể cùng vai trò tương ứng.

## Xây dựng chuỗi truy vết xuyên suốt

### Liên kết Request, Approval, Operation và Resource

Nền tảng nên tạo các định danh ổn định cho những đối tượng trong workflow:

- `requestId`: định danh yêu cầu do người dùng hoặc hệ thống gửi.
- `approvalId`: định danh một quyết định phê duyệt hoặc một bước phê duyệt.
- `operationId`: định danh tiến trình thực thi request.
- `resourceId`: định danh tài nguyên được tạo hoặc thay đổi.
- `eventId`: định danh duy nhất của từng sự kiện audit.
- `correlationId` hoặc `traceId`: liên kết các lời gọi và sự kiện kỹ thuật trong cùng hành trình.

Một request có thể cần nhiều approval; một operation có thể tạo hoặc cập nhật nhiều resource. Vì vậy, không nên giả định mọi đối tượng đều có quan hệ một-một. Cần giữ liên kết rõ ràng giữa chúng để truy vấn lịch sử theo request, operation hoặc resource.

Ví dụ, request `req-42` có thể tạo operation `op-81`, cần approval `apr-17` và tạo ra resource `db-prod-09`. Khi người vận hành mở trang database, họ có thể lần ngược từ resource tới operation, approval và requester. Khi điều tra một quyết định phê duyệt, họ có thể xem operation và các resource được phép thay đổi bởi quyết định đó.

### Duy trì ngữ cảnh qua các ranh giới dịch vụ

Khi API tiếp nhận request, nó nên tạo hoặc xác nhận request ID và correlation ID. Các định danh này cần được truyền qua hàng đợi, workflow engine, worker và adapter hạ tầng. Mỗi thành phần ghi lại sự kiện với cùng tham chiếu để có thể dựng lại chuỗi xử lý.

Ngữ cảnh cần truyền gồm các thông tin có mục đích rõ ràng:

- Danh tính người hoặc workload khởi tạo.
- Nhóm hoặc tenant trong phạm vi được xác thực.
- Request, operation và correlation ID.
- Hành động và tài nguyên mục tiêu.
- Tham chiếu tới approval và quyết định policy có liên quan.
- Thời điểm hoặc phiên bản context cần thiết để giải thích hành động.

Không nên truyền toàn bộ access token, cookie, secret hoặc dữ liệu cá nhân qua message chỉ để tiện truy vết. Thường chỉ cần lưu subject identifier, issuer, client/workload identity và các tham chiếu có thể kiểm tra. Nếu cần xác thực giữa các dịch vụ, dùng cơ chế token exchange hoặc workload identity theo chuẩn của tổ chức, với audience và scope phù hợp.

### Phân biệt correlation với danh tính

`correlationId` giúp gom các sự kiện thuộc cùng một hành trình. Nó không chứng minh ai đã gửi yêu cầu hoặc ai được quyền thực hiện. Tương tự, `requestId` không phải bằng chứng xác thực. Danh tính cần đến từ cơ chế authentication đáng tin cậy và được lưu cùng sự kiện.

Một hệ thống có thể nhận correlation ID do client gửi để kết nối log của client với server, nhưng cần xác thực định dạng và tránh cho phép giá trị do người dùng kiểm soát ghi đè ID nội bộ của một request khác. Server nên tạo ID nội bộ và lưu giá trị bên ngoài như một tham chiếu riêng nếu cần.

### Minh họa chuỗi trách nhiệm

```mermaid
sequenceDiagram
    actor Dev as Requester
    participant API as Platform API
    participant Policy as Policy Engine
    actor Lead as Approver
    participant WF as Workflow Engine
    participant Worker as Provisioner
    participant Cloud as Infrastructure API
    Dev->>API: Gửi request req-42
    API->>API: Xác thực subject và ghi request.created
    API->>Policy: Đánh giá quyền và guardrail
    Policy-->>API: ALLOW + policy version
    API->>Lead: Yêu cầu phê duyệt apr-17
    Lead-->>API: APPROVED cho request version đã xem
    API->>WF: Tạo operation op-81
    WF->>Worker: Gửi job có request/approval reference
    Worker->>Cloud: Gọi API bằng workload identity
    Cloud-->>Worker: Resource db-prod-09
    Worker->>WF: Kết quả provision và verification
    WF-->>API: Cập nhật operation
    API-->>Dev: Trả trạng thái và resource reference
```

Sơ đồ thể hiện ba chủ thể có trách nhiệm khác nhau: requester khởi tạo, approver chấp thuận trong phạm vi cụ thể và worker thực hiện bằng danh tính workload. Policy engine đưa ra đánh giá tự động riêng; nó không thay thế quyết định của approver.

## Xác định danh tính requester

### Người dùng trực tiếp và workload tự động

Requester có thể là con người hoặc một hệ thống tự động. Hai trường hợp cần được phân biệt:

- Người dùng đăng nhập qua Portal hoặc CLI thường có subject trong identity provider, cùng thông tin issuer và phương thức xác thực.
- Pipeline hoặc workload gọi API bằng workload identity, service account hoặc client credential được cấp cho một ứng dụng.

Không nên chỉ lưu tên hiển thị như `Nguyen Van A` hoặc `deployment-bot`. Tên có thể trùng, đổi hoặc bị tái sử dụng. Nên lưu định danh ổn định theo issuer hoặc hệ thống danh tính, ví dụ `issuer + subject`, cùng loại chủ thể và thông tin client khi phù hợp.

Ví dụ một bản ghi requester:

```json
{
  "requester": {
    "type": "human",
    "issuer": "https://identity.example.com",
    "subject": "user-1842",
    "displayName": "Linh Nguyen",
    "clientId": "developer-portal"
  }
}
```

Đối với workload:

```json
{
  "requester": {
    "type": "workload",
    "issuer": "https://identity.example.com",
    "subject": "spiffe://platform/ci/orders-api-pipeline",
    "clientId": "orders-api-pipeline"
  }
}
```

Các giá trị trên chỉ minh họa cấu trúc. Không nên giả định email hoặc display name là định danh ổn định. Nếu cần lưu thông tin hiển thị, hãy tách nó khỏi định danh chính và cập nhật theo nguồn danh tính có thẩm quyền.

### Phân biệt requester với owner và beneficiary

Người gửi request có thể đang làm việc thay mặt một nhóm hoặc dịch vụ. Ví dụ, pipeline của `orders-api` yêu cầu môi trường preview cho một pull request. Requester là workload identity của pipeline; beneficiary là dịch vụ `orders-api`; owner là `team-commerce`.

Backend cần xác minh mối quan hệ này. Không được tin `owner` hoặc `requestedFor` chỉ vì client gửi chúng trong JSON. Người hoặc workload gọi phải có quyền yêu cầu hành động cho beneficiary tương ứng. Quyết định này cần được lưu để sau này có thể giải thích vì sao một request được chấp nhận hoặc từ chối.

### Lưu thông tin xác thực ở mức đủ dùng

Audit thường cần biết chủ thể nào đã được xác thực và bằng cơ chế nào, nhưng không cần lưu credential. Không ghi access token, refresh token, password, private key hoặc cookie vào request record, event payload hay log.

Có thể lưu issuer, subject, client ID, authentication method hoặc mức độ xác thực nếu chính sách yêu cầu. Thông tin này giúp kiểm tra nguồn danh tính mà không lưu bí mật dùng để đăng nhập.

## Ghi nhận quyết định phê duyệt

### Approval là một quyết định có ngữ cảnh

Một bản ghi phê duyệt không nên chỉ có `approved: true`. Cần biết ai quyết định, quyết định cho request nào, phạm vi nào, vào thời điểm nào và dựa trên dữ liệu nào.

Thông tin tối thiểu cho một approval decision có thể gồm:

- `approvalId` và `requestId` liên quan.
- Danh tính approver và vai trò tại thời điểm quyết định.
- Quyết định: approve, reject, request changes hoặc abstain nếu quy trình có hỗ trợ.
- Thời điểm quyết định.
- Phạm vi được duyệt: resource, environment, action và giới hạn cụ thể.
- Lý do hoặc ghi chú cần thiết.
- Phiên bản policy và snapshot các điều kiện quan trọng.
- Kết quả kiểm tra quyền của approver.

Ví dụ:

```json
{
  "approvalId": "apr-17",
  "requestId": "req-42",
  "approver": {
    "type": "human",
    "issuer": "https://identity.example.com",
    "subject": "user-0911",
    "role": "production-approver"
  },
  "decision": "APPROVED",
  "scope": {
    "action": "database.create",
    "serviceId": "orders-api",
    "environment": "production",
    "region": "ap-southeast-1"
  },
  "policyVersion": "prod-resource-policy-12",
  "decidedAt": "2026-12-01T03:00:00Z",
  "reason": "Đã xác nhận nhu cầu lưu trữ cho đợt phát hành."
}
```

Phạm vi giúp tránh việc một approval chung bị tái sử dụng cho hành động hoặc tài nguyên khác. Nếu người dùng thay đổi request sau khi được duyệt, hệ thống cần xác định thay đổi có nằm trong phạm vi đã duyệt hay cần xin approval mới.

### Tách phê duyệt của con người và đánh giá policy tự động

Policy engine có thể tự động quyết định một request đáp ứng guardrail hay không. Đây là một quyết định có thể kiểm toán, nhưng không nên ghi nhầm thành approval của một con người.

Nên lưu riêng:

- **Human approval**: người có thẩm quyền xem xét và quyết định.
- **Policy evaluation**: hệ thống đánh giá quy tắc, trả kết quả và phiên bản policy.
- **Admission decision**: quyết định cuối cùng của workflow về việc có được tiếp tục hay không, dựa trên các điều kiện cần thiết.

Ví dụ, một người quản lý có thể phê duyệt nhu cầu cấp database production, nhưng policy engine vẫn từ chối vì vùng triển khai không được phép. Ngược lại, policy có thể đạt nhưng workflow vẫn chờ approval bắt buộc. Các kết quả này cần được biểu diễn độc lập để không làm sai lệch trách nhiệm.

### Phân quyền approver và tránh tự phê duyệt

Với thao tác nhạy cảm, tổ chức có thể yêu cầu người phê duyệt khác requester. Đây là nguyên tắc phân tách nhiệm vụ (*separation of duties*). Quy tắc có thể yêu cầu:

- Người yêu cầu không được tự phê duyệt request của chính mình.
- Approver phải thuộc nhóm hoặc vai trò có thẩm quyền tại thời điểm quyết định.
- Một số hành động cần hai người phê duyệt độc lập.
- Người phê duyệt không được phê duyệt vượt phạm vi resource hoặc environment được giao.
- Quyền phê duyệt bị thu hồi phải có hiệu lực cho các quyết định mới.

Nếu tổ chức cho phép ngoại lệ tự phê duyệt trong trường hợp khẩn cấp, cần có policy riêng, lý do bắt buộc, audit và bước review sau sự kiện. Không nên âm thầm bỏ qua separation of duties vì workflow đang thiếu người duyệt.

### Phê duyệt có thời hạn và điều kiện

Approval có thể hết hiệu lực sau một khoảng thời gian hoặc khi request thay đổi. Ví dụ, phê duyệt cấp database production có thể chỉ có hiệu lực trong 24 giờ và cho đúng region, service cùng resource profile đã nêu.

Trước khi thực thi, workflow cần xác minh approval còn hiệu lực, chưa bị thu hồi và vẫn khớp với nội dung request. Nếu dữ liệu đầu vào quan trọng thay đổi sau phê duyệt, cần đánh giá lại policy hoặc yêu cầu duyệt lại theo quy tắc.

## Xác định danh tính executor

### Vì sao executor thường khác requester?

Workflow của Platform có thể chạy trong vài giây hoặc kéo dài nhiều phút. Không nên giữ access token người dùng để worker sử dụng trong toàn bộ thời gian đó. Thay vào đó, worker thường dùng workload identity hoặc service identity có quyền hẹp để thực hiện hành động kỹ thuật.

Điều này tạo ra hai câu hỏi khác nhau:

- Ai đã yêu cầu hoặc cho phép hành động?
- Danh tính nào thực sự gọi API hạ tầng và thay đổi tài nguyên?

Audit cần trả lời cả hai. Nếu chỉ ghi executor, tổ chức không biết ai khởi tạo nhu cầu. Nếu chỉ ghi requester, tổ chức không biết service account nào đã thực hiện thay đổi.

### Quyền tối thiểu cho worker

Mỗi executor nên có phạm vi quyền phù hợp với loại công việc. Worker tạo namespace không nhất thiết cần quyền đọc mọi secret trong cluster. Worker đăng ký catalog không cần quyền sửa network policy production.

Có thể tách workload identity theo:

- Loại workflow hoặc hành động.
- Môi trường development, staging và production.
- Tenant, project hoặc phạm vi tài nguyên.
- Hệ thống đích như cloud, Kubernetes, secret manager hoặc CI/CD.

Nếu dùng một service account chung cho mọi workflow, blast radius khi credential bị lộ sẽ lớn và audit khó xác định thành phần nào đã thực hiện hành động. Hãy ưu tiên danh tính riêng hoặc token có audience/scope giới hạn.

### Ghi nhận quyền được sử dụng khi thực thi

Ngoài executor identity, sự kiện thực thi nên lưu hành động, resource target, quyền hoặc scope có liên quan, adapter được gọi và kết quả. Với các hành động quan trọng, nên lưu phiên bản cấu hình hoặc policy đã được đánh giá.

Không cần ghi toàn bộ IAM policy vào từng event. Có thể lưu ID hoặc version của policy cùng kết quả đánh giá, đồng thời giữ snapshot ở kho kiểm toán nếu cần tái dựng chính xác. Điều quan trọng là snapshot hoặc version phải còn truy xuất được trong thời hạn lưu giữ.

### Trường hợp thực thi thay mặt người dùng

Một số hệ thống hỗ trợ delegated identity hoặc token exchange để executor hành động trong phạm vi quyền của người dùng. Nếu sử dụng, cần lưu rõ:

- Subject ban đầu.
- Workload/executor identity.
- Actor được ủy quyền hoặc delegation chain.
- Audience, scope và thời hạn token đã đổi.
- Hành động cụ thể được phép thực hiện.

Không nên gọi mọi thao tác của worker là “thực hiện bởi requester”. Hệ thống cần giữ riêng danh tính con người và workload, ngay cả khi quyền được ủy quyền từ người dùng.

## Mô hình sự kiện audit

### Một event cần ghi ai, làm gì, trên đối tượng nào

Audit event nên có cấu trúc nhất quán để truy vấn và đối chiếu. Ví dụ:

```json
{
  "eventId": "evt-5a71",
  "eventType": "resource.provision.completed",
  "occurredAt": "2026-12-01T03:04:22Z",
  "requestId": "req-42",
  "approvalId": "apr-17",
  "operationId": "op-81",
  "correlationId": "corr-a91",
  "actor": {
    "type": "workload",
    "issuer": "https://identity.example.com",
    "subject": "spiffe://platform/provisioner/database"
  },
  "initiator": {
    "type": "human",
    "issuer": "https://identity.example.com",
    "subject": "user-1842"
  },
  "action": "database.create",
  "resource": {
    "type": "database",
    "id": "db-prod-09",
    "environment": "production"
  },
  "result": "SUCCEEDED",
  "policy": {
    "id": "prod-resource-policy",
    "version": "12",
    "decision": "ALLOW"
  },
  "executor": {
    "service": "database-provisioner",
    "adapter": "cloud-database-adapter"
  }
}
```

Trong ví dụ, `actor` là workload thực sự gọi API tạo database; `initiator` là người khởi tạo request. Cấu trúc thực tế có thể dùng các trường khác, nhưng phải phân biệt được hai vai trò.

### Ghi sự kiện theo từng giai đoạn

Một request thường tạo ra nhiều sự kiện thay vì một bản ghi tổng kết duy nhất. Ví dụ:

| Sự kiện | Actor | Nội dung cần lưu |
|---|---|---|
| `request.created` | Requester | Request ID, subject, action, target và đầu vào đã được lọc |
| `request.validated` | API/service | Kết quả schema, nghiệp vụ và phiên bản validator |
| `policy.evaluated` | Policy engine | Policy ID/version, decision và lý do có thể công bố |
| `approval.requested` | Workflow | Approver role, scope và hạn phê duyệt |
| `approval.decided` | Approver | Subject, decision, timestamp, scope và reason |
| `operation.started` | Workflow engine | Operation ID, executor/workload identity và request reference |
| `resource.provisioned` | Provisioner | Resource ID, adapter, kết quả và thời điểm |
| `resource.verified` | Verification worker | Điều kiện kiểm tra và kết quả |
| `operation.completed` | Workflow engine | Kết quả cuối, thời gian và liên kết tài nguyên |
| `operation.failed` | Workflow/adapter | Bước lỗi, mã lỗi, retry count và correlation ID |
| `operation.cancelled` | Requester hoặc operator | Chủ thể yêu cầu hủy và trạng thái bù trừ |

Không phải mọi workflow đều cần đúng các event type trên. Hãy xác định các sự kiện quan trọng cần lưu để tái dựng trách nhiệm và kết quả. Event name nên ổn định và có quy ước namespace để hệ thống phân tích không phải dựa vào câu thông báo tự do.

### Event append-only và chống sửa đổi trái phép

Audit cần có khả năng phát hiện việc sửa hoặc xóa trái phép. Có thể dùng kho append-only, quyền ghi một chiều, retention lock, checksum hoặc hash chain, chữ ký và bản sao lưu tách biệt tùy mức độ rủi ro.

Không nên tuyên bố dữ liệu “bất biến tuyệt đối” chỉ vì ứng dụng không có nút xóa. Quản trị viên hạ tầng hoặc tài khoản đặc quyền vẫn có thể tác động tới hệ thống lưu trữ nếu không có kiểm soát bổ sung. Cần phân tách quyền quản trị, ghi nhận thao tác quản trị, bảo vệ khóa ký và kiểm tra định kỳ khả năng phát hiện thay đổi.

Nếu dùng hash chain, mỗi event có thể chứa hash của event trước hoặc tham chiếu tới checkpoint đã ký. Cơ chế này giúp phát hiện sửa đổi trong chuỗi khi đối chiếu được với checkpoint đáng tin cậy. Nó không tự bảo đảm tính đúng của dữ liệu đầu vào; nguồn danh tính và quy trình tạo event vẫn phải được bảo vệ.

### Đồng bộ thời gian và thứ tự sự kiện

Các thành phần workflow có thể chạy trên nhiều máy hoặc vùng khác nhau. Đồng hồ hệ thống có thể lệch nhau, nên timestamp đơn lẻ không phải lúc nào cũng đủ để xác định thứ tự chính xác.

Nên:

- Đồng bộ đồng hồ bằng cơ chế thời gian đáng tin cậy.
- Ghi timestamp UTC theo định dạng chuẩn.
- Lưu sequence number hoặc version khi cần thứ tự trong một operation.
- Giữ event ID duy nhất và liên kết predecessor/causation ID khi có thể.
- Phân biệt thời điểm sự kiện xảy ra với thời điểm hệ thống nhận hoặc ghi event.

Với message queue, event có thể đến trễ hoặc được giao lại. Hệ thống tiêu thụ cần xử lý event trùng bằng event ID hoặc idempotent handler. Không nên suy luận rằng event được ghi sau luôn là hành động xảy ra sau nếu hệ thống phân tán không bảo đảm thứ tự.

## Truyền danh tính qua queue và workflow bất đồng bộ

Khi API tiếp nhận request và đưa message vào queue, worker có thể xử lý sau đó với một workload identity khác. Message cần giữ tham chiếu tới requester, approval và request context, nhưng không nên chứa bearer token dài hạn.

Một payload minh họa:

```json
{
  "messageId": "msg-71",
  "requestId": "req-42",
  "operationId": "op-81",
  "correlationId": "corr-a91",
  "requestedBy": {
    "issuer": "https://identity.example.com",
    "subject": "user-1842",
    "type": "human"
  },
  "beneficiary": {
    "serviceId": "orders-api",
    "owner": "team-commerce"
  },
  "approvalRef": "apr-17",
  "action": "database.create",
  "target": {
    "environment": "production",
    "region": "ap-southeast-1"
  }
}
```

Worker cần kiểm tra message đến từ queue đáng tin cậy, request còn hợp lệ, approval còn hiệu lực và phạm vi được duyệt khớp với target. Sau đó worker xác thực bằng workload identity riêng để gọi hệ thống đích. Các thông tin trong message là context cần đối chiếu với request store; không nên xem chúng là bằng chứng độc lập nếu producer có thể bị giả mạo.

Nếu message được retry hoặc chuyển sang dead-letter queue, các tham chiếu request và operation cần được giữ lại để người vận hành tiếp tục điều tra. Khi một operator chạy lại operation, hệ thống cần ghi actor là operator và loại hành động là retry/resume, không ghi đè requester ban đầu.

## Xử lý thay đổi, retry và thao tác thủ công

### Request thay đổi sau phê duyệt

Nếu requester thay đổi region, resource profile hoặc phạm vi quyền sau khi approval được cấp, workflow phải xác định thay đổi đó có làm mất hiệu lực approval hay không. Những trường quan trọng nên được đóng dấu hoặc lưu snapshot tại thời điểm phê duyệt. Có thể dùng request version hoặc hash của phần payload được duyệt để so sánh.

Nếu payload hiện tại khác phần đã duyệt ở trường có ý nghĩa bảo mật hoặc chi phí, yêu cầu cần quay lại bước đánh giá hoặc phê duyệt. Không nên chỉ giữ approval ID cũ và tiếp tục thực thi một nội dung khác.

### Retry không làm mất nguồn gốc

Retry là một lần thực thi bổ sung của operation hoặc một operation mới liên kết với request ban đầu. Mỗi lần thử nên có attempt ID, executor identity, thời gian và kết quả riêng. Điều này giúp phân biệt worker nào thực hiện lần đầu, lần nào retry và lần nào thành công.

Với thao tác không idempotent, trước khi retry cần kiểm tra trạng thái hệ thống đích để tránh tạo tài nguyên trùng. Nếu operator phải can thiệp, ghi lại lý do và chủ thể thực hiện. Không sửa event cũ để biến lần thất bại thành thành công; hãy ghi event mới thể hiện kết quả phục hồi.

### Thao tác thủ công trong workflow

Một số workflow cần operator sửa cấu hình, cấp quyền hoặc hoàn tất bước phụ thuộc. Sự kiện thủ công cần có:

- Danh tính operator và vai trò tại thời điểm thao tác.
- Operation và resource liên quan.
- Hành động cụ thể và dữ liệu thay đổi đã được lọc.
- Lý do hoặc ticket/change reference nếu quy trình yêu cầu.
- Thời điểm bắt đầu và kết thúc.
- Kết quả cùng bước workflow được tiếp tục.

Nếu thao tác dùng tài khoản break-glass, cần ghi nhận cơ chế kích hoạt, phạm vi quyền, thời hạn và bước review sau sự kiện. Không nên để thao tác ngoài workflow trở thành khoảng trống trong audit.

## Bảo vệ audit và dữ liệu danh tính

Audit cần đủ chi tiết để điều tra nhưng không nên trở thành nơi lưu trữ mọi dữ liệu cá nhân hoặc bí mật của hệ thống.

Các nguyên tắc quan trọng:

- Thu thập định danh và thuộc tính cần thiết cho trách nhiệm, phân quyền và điều tra.
- Không lưu access token, refresh token, password, private key hoặc secret value.
- Giới hạn quyền đọc audit theo vai trò và mục đích công việc.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Phân tách quyền tạo event, đọc event, quản trị retention và xóa theo chính sách.
- Dùng append-only hoặc cơ chế phát hiện sửa đổi phù hợp với mức độ rủi ro.
- Quy định retention, legal hold và quy trình xóa dữ liệu theo yêu cầu tổ chức.
- Ghi audit cho việc truy cập và thay đổi chính hệ thống audit.
- Tránh đưa dữ liệu nhạy cảm vào reason, free-text comment hoặc exception detail.

Display name, email hoặc thông tin nhóm có thể thay đổi theo thời gian. Nếu cần tái dựng vai trò tại thời điểm quyết định, lưu định danh ổn định và snapshot các thuộc tính phân quyền quan trọng hoặc tham chiếu tới bản ghi lịch sử có thể truy xuất. Không nên chỉ truy vấn trạng thái nhóm hiện tại rồi suy luận người dùng từng có quyền trong quá khứ.

## Ví dụ xuyên suốt: phê duyệt và tạo database production

Một lập trình viên thuộc `team-commerce` cần tạo database production cho `orders-api`.

**1. Khởi tạo:** Lập trình viên đăng nhập Portal và gửi request `req-42`. API xác thực subject từ identity provider, kiểm tra quyền yêu cầu thay mặt `team-commerce` và lưu payload cùng request version. Event `request.created` ghi requester, beneficiary, action và correlation ID.

**2. Đánh giá policy:** Policy engine kiểm tra region, resource profile, quota và guardrail. Kết quả `ALLOW` được lưu cùng policy ID/version. Nếu policy từ chối, request dừng và audit ghi mã lý do.

**3. Yêu cầu phê duyệt:** Workflow tạo approval `apr-17` cho vai trò `production-approver`. Trưởng nhóm đăng nhập, xem phạm vi request và quyết định `APPROVED`. Hệ thống ghi subject của approver, thời điểm, reason và request version đã duyệt. Nếu approver trùng requester trong trường hợp policy cấm tự duyệt, quyết định phải bị từ chối.

**4. Bắt đầu thực thi:** Sau khi xác minh approval còn hiệu lực và khớp payload, workflow tạo operation `op-81` rồi gửi message tới queue. Worker `database-provisioner` nhận message, xác thực bằng workload identity và kiểm tra lại phạm vi quyền trước khi gọi cloud API.

**5. Cấp phát:** Executor tạo database `db-prod-09`, cấu hình backup và encryption theo policy. Các event ghi actor là workload identity, resource ID, adapter, kết quả và thời gian. Credential không được đưa vào message hoặc log; secret manager tạo secret reference riêng.

**6. Xác minh:** Verification worker kiểm tra database tồn tại, cấu hình backup/encryption, quyền truy cập từ workload được phép và kết nối thử. Operation chỉ được đánh dấu thành công khi các điều kiện đã công bố đạt.

**7. Công bố:** Catalog liên kết database với `orders-api`, `team-commerce` và môi trường production. Portal hiển thị requester, approver, operation status, resource ID và liên kết tài liệu phù hợp với quyền của người xem.

Nếu bước cấp phát timeout, worker truy vấn trạng thái hệ thống đích trước khi retry. Nếu operator phải tiếp tục thủ công, event mới ghi actor là operator và tham chiếu operation cũ. Nhờ đó, lịch sử vẫn cho thấy ai khởi tạo, ai duyệt, workload nào thực thi và ai đã can thiệp khi cần.

## Truy vấn audit để trả lời câu hỏi vận hành

Khi mô hình dữ liệu có định danh và event type nhất quán, có thể hỗ trợ các truy vấn như:

| Câu hỏi | Cách truy vấn |
|---|---|
| Ai yêu cầu tạo resource này? | Tìm `resourceId`, lần ngược operation và request tới `request.created` |
| Ai phê duyệt thay đổi production? | Lọc `approval.decided` theo request ID, resource và action |
| Worker nào thực sự tạo tài nguyên? | Tìm `resource.provisioned` và đọc actor/executor identity |
| Policy nào cho phép thao tác? | Đọc policy ID/version và decision trong event đánh giá |
| Ai đã retry hoặc can thiệp thủ công? | Lọc event retry/resume/operator action theo operation ID |
| Có thay đổi nào vượt phạm vi được duyệt? | So sánh request version/payload snapshot với approval scope và execution target |
| Request mất bao lâu từ lúc gửi tới lúc hoàn tất? | Tính thời gian giữa request.created và operation.completed |

Các truy vấn này cần tôn trọng quyền đọc audit. Một lập trình viên có thể xem lịch sử của dịch vụ mình sở hữu, trong khi chi tiết danh tính hoặc hoạt động của nhóm khác chỉ hiển thị cho vai trò được phép.

## Những sai lầm thường gặp

- **Chỉ lưu `createdBy`**: không phân biệt requester, approver và executor. Hãy lưu actor riêng cho từng sự kiện.
- **Dùng display name làm định danh**: tên có thể trùng hoặc thay đổi. Hãy lưu issuer và subject ổn định.
- **Tin owner do client gửi**: người dùng có thể khai báo thay mặt nhóm khác. Backend phải xác minh quyền trên beneficiary.
- **Ghi approval thành một boolean**: không biết ai duyệt, duyệt nội dung nào và dựa trên policy nào. Hãy lưu decision, scope, actor và timestamp.
- **Coi policy engine là người phê duyệt**: quyết định tự động và approval của con người có ý nghĩa khác nhau. Hãy ghi riêng.
- **Dùng requester token cho worker trong thời gian dài**: tăng rủi ro lộ credential và quyền quá rộng. Hãy dùng workload identity hoặc token exchange có scope hẹp.
- **Chỉ truyền correlation ID**: có thể nối log nhưng không chứng minh danh tính. Hãy lưu actor đã xác thực cùng event.
- **Đưa bearer token vào queue**: message có thể được lưu, retry hoặc đưa vào dead-letter queue. Hãy truyền identity reference và dùng xác thực workload riêng.
- **Ghi đè lịch sử khi retry**: mất dấu lần thực thi thất bại và người can thiệp. Hãy tạo event mới cho từng attempt.
- **Cho phép approval cũ áp dụng cho payload mới**: phạm vi được duyệt có thể không còn đúng. Hãy kiểm tra request version hoặc snapshot trước thực thi.
- **Cho rằng audit không thể sửa chỉ vì append-only ở ứng dụng**: tài khoản quản trị vẫn có thể tác động storage. Hãy phân tách quyền và bổ sung kiểm soát chống sửa đổi.
- **Lưu quá nhiều dữ liệu nhạy cảm**: audit trở thành nguồn rò rỉ mới. Hãy giảm thiểu dữ liệu và áp dụng retention phù hợp.

## Checklist thiết kế khả năng truy vết

- [ ] Requester được xác định bằng issuer và subject ổn định.
- [ ] Người yêu cầu được phân biệt với owner hoặc beneficiary.
- [ ] Approver được xác minh quyền và lưu decision cùng scope, timestamp, reason.
- [ ] Human approval được phân biệt với policy evaluation tự động.
- [ ] Approval gắn với request version hoặc payload đã duyệt.
- [ ] Executor/workload identity có quyền tối thiểu và được ghi nhận riêng.
- [ ] Request, approval, operation, resource và event có định danh liên kết.
- [ ] Correlation ID được truyền xuyên suốt mà không bị nhầm với danh tính.
- [ ] Queue không chứa bearer token hoặc secret dài hạn.
- [ ] Retry, resume và thao tác thủ công tạo event riêng.
- [ ] Audit có bảo vệ chống sửa đổi, kiểm soát quyền đọc và retention.
- [ ] Timestamp, sequence và event ID đủ để dựng lại thứ tự xử lý.
- [ ] Có thể truy vấn ai yêu cầu, ai duyệt, ai thực thi và tài nguyên nào bị tác động.

Truy vết requester, approver và executor biến workflow tự phục vụ thành một quy trình có thể giải thích và kiểm toán. Khi mỗi quyết định và hành động được gắn với đúng chủ thể, đúng phạm vi và đúng thời điểm, đội nền tảng có thể điều tra sự cố, chứng minh việc tuân thủ và cải thiện tự động hóa mà vẫn giữ được trách nhiệm rõ ràng.
