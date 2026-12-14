# Theo dõi hoạt động đổi token mà không ghi lộ nội dung token

Pipeline CI/CD thường dùng liên kết danh tính (identity federation) để đổi một token xác thực do nền tảng CI cấp thành credential ngắn hạn của cloud hoặc dịch vụ đích. Cơ chế này giúp tránh lưu access key dài hạn trong repository và runner. Tuy nhiên, quá trình đổi token vẫn cần được giám sát: đội bảo mật cần biết workload nào yêu cầu quyền, hệ thống nào đã cấp token, policy nào được áp dụng, token được đổi cho audience nào và credential sau đổi đã được dùng để truy cập tài nguyên gì.

Sai lầm phổ biến là bật log HTTP hoặc debug SDK rồi ghi nguyên header Authorization, JWT assertion, request body hoặc response của endpoint đổi token. Những dữ liệu này có thể chứa bearer token, refresh token, client assertion hoặc access token có thể dùng trực tiếp để truy cập hệ thống. Một bản ghi log vô tình trở thành kho credential thứ hai, thường có nhiều người và hệ thống được phép đọc hơn secret manager ban đầu.

Mục tiêu của giám sát là ghi nhận **sự kiện và ngữ cảnh xác thực**, không lưu bí mật xác thực. Log cần đủ thông tin để truy vết principal, workload, policy, quyết định cấp quyền và hành động tiếp theo, nhưng không chứa token thô, chữ ký, secret hoặc toàn bộ payload claim. Muốn đạt được điều đó, cần thiết kế trường log theo allowlist, che dữ liệu ngay tại nguồn, bảo vệ toàn bộ đường truyền log và kiểm thử cả đường thành công lẫn đường lỗi.

Bài học này tập trung vào việc theo dõi hoạt động đổi token trong pipeline CI/CD, đặc biệt với OIDC và workload identity federation. Các nguyên tắc cũng áp dụng cho STS, OAuth token exchange, service account và các hệ thống cấp credential ngắn hạn khác.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Mô tả luồng đổi token từ nền tảng CI qua identity provider hoặc STS đến dịch vụ đích.
- Phân biệt dữ liệu sự kiện có thể ghi log với token, secret và claim cần bảo vệ.
- Thiết kế schema log theo allowlist để truy vết issuer, subject, audience, workload, policy và kết quả.
- Cấu hình redaction ở ứng dụng, proxy, SDK, collector, APM và hệ thống lưu trữ.
- Liên kết sự kiện cấp token với hoạt động truy cập tài nguyên mà không dùng token thô làm correlation key.
- Phát hiện hoạt động đổi token bất thường và xử lý sự cố khi token hoặc log bị lộ.
- Kiểm thử để chứng minh token không xuất hiện trong log, trace, metric, báo cáo hoặc thông báo lỗi.

## 1. Hiểu luồng đổi token và các điểm cần quan sát

### Luồng OIDC/workload identity phổ biến

Một pipeline có thể thực hiện các bước sau:

1. Job CI được kích hoạt bởi một sự kiện hoặc yêu cầu phát hành.
2. Nền tảng CI xác thực workflow và phát hành OIDC assertion hoặc ID token ngắn hạn.
3. Job gửi assertion đến identity provider, Security Token Service (STS) hoặc endpoint token exchange của dịch vụ đích.
4. Hệ thống đích xác minh chữ ký, issuer, audience, thời hạn và các claim được dùng trong trust policy.
5. Nếu điều kiện hợp lệ, hệ thống đích cấp credential ngắn hạn với role và scope được phép.
6. Job dùng credential đó để đọc artifact, ghi registry hoặc triển khai dịch vụ.
7. Hệ thống đích ghi audit event cho các thao tác tài nguyên.

```mermaid
sequenceDiagram
    participant CI as Nền tảng CI
    participant Job as Job/Runner
    participant STS as Identity Provider / STS
    participant Cloud as Dịch vụ đích
    participant Log as Hệ thống audit

    CI->>Job: Cấp OIDC assertion
    Job->>STS: Yêu cầu đổi token
    STS->>STS: Xác minh issuer, audience, subject và policy
    STS-->>Job: Credential ngắn hạn hoặc từ chối
    STS->>Log: Ghi sự kiện đổi token đã lọc
    Job->>Cloud: Gọi API bằng credential ngắn hạn
    Cloud->>Log: Ghi principal, tài nguyên và hành động
    Log->>Log: Liên kết sự kiện bằng request/run ID
```

Không phải mọi nền tảng đều có cùng số bước hoặc cùng tên trường. Có hệ thống CI phát hành ID token, có hệ thống dùng client assertion hoặc broker trung gian; một số dịch vụ trả về session credential thay vì access token OAuth. Hãy xác định đúng endpoint và luồng thực tế trước khi cấu hình log.

### Ba nhóm sự kiện cần liên kết

- **Sự kiện phát hành assertion:** nền tảng CI tạo token cho một workflow. Sự kiện này giúp xác định workload nào được phép yêu cầu token.
- **Sự kiện đổi token:** STS hoặc identity provider chấp nhận hay từ chối yêu cầu, áp dụng trust policy nào và cấp principal/role nào.
- **Sự kiện sử dụng credential:** dịch vụ đích ghi nhận principal ngắn hạn đã gọi API nào, trên tài nguyên nào và kết quả ra sao.

Một sự kiện đổi token thành công không chứng minh mọi thao tác tiếp theo đều hợp lệ. Tương tự, một lần đổi token bị từ chối không có nghĩa không có hoạt động đáng ngờ; có thể có nhiều lần thử, nhiều issuer hoặc một credential cũ đang được dùng ở nơi khác. Hãy liên kết log của cả ba nhóm để điều tra đầy đủ.

## 2. Phân loại dữ liệu trước khi ghi log

### Tuyệt đối không ghi token hoặc bí mật xác thực

Không ghi các giá trị sau vào log, trace, metric label, artifact, cache, báo cáo hoặc thông báo:

- JWT assertion, ID token, access token, refresh token hoặc token sau khi đổi.
- Header Authorization, cookie xác thực hoặc session cookie.
- Client secret, private key, shared secret, signing key hoặc giá trị credential tĩnh.
- Request body chứa trường như assertion, subject_token, client_assertion, access_token, refresh_token hoặc client_secret.
- Response body của endpoint token exchange nếu có chứa token, secret hoặc material xác thực.
- Chữ ký JWT, khóa bí mật hoặc nội dung nhạy cảm được mã hóa/đóng gói cùng token.

Không ghi token rồi dựa vào việc hệ thống log tự che một phần chuỗi. Không dùng token thật làm ví dụ trong tài liệu, ticket, screenshot hoặc dữ liệu kiểm thử. Nếu token đã xuất hiện trong log, hãy coi đó là một sự cố credential và xử lý theo quy trình ứng phó.

### Không ghi toàn bộ JWT đã giải mã

JWT thường có header, payload và chữ ký. Giải mã Base64URL phần header hoặc payload không chứng minh token hợp lệ; việc giải mã cũng không làm dữ liệu trở nên an toàn để ghi log. Payload có thể chứa subject, email, nhóm, repository, ref, environment, thông tin người dùng hoặc claim nội bộ.

Không log nguyên chuỗi JWT, cũng không log toàn bộ payload đã giải mã. Thay vào đó, chỉ trích xuất các trường đã được phê duyệt và cần thiết cho mục đích kiểm toán. Chỉ sử dụng claim sau khi token đã được xác minh theo đúng quy trình; không lấy dữ liệu từ token chưa xác minh làm căn cứ tin cậy hoặc đưa vào dashboard như danh tính hợp lệ.

### Trường có thể ghi log nếu được phê duyệt

Một bản ghi đổi token có thể bao gồm:

| Nhóm | Trường ví dụ | Lưu ý |
|---|---|---|
| Sự kiện | event_type, timestamp, outcome, reason_code | Dùng mã lỗi đã chuẩn hóa; không đưa token vào thông báo lỗi |
| Tương quan | event_id, request_id, trace_id, workflow_run_id | ID phải là mã tham chiếu, không phải credential |
| Issuer | issuer_id hoặc issuer URL đã chuẩn hóa | Chỉ ghi issuer đã được xác minh hoặc nguồn request theo trạng thái riêng |
| Workload | repository_id, workflow_ref, job_name, runner_group | Chỉ ghi các trường cần thiết; phân loại mức độ nhạy cảm |
| Subject | subject_ref đã chuẩn hóa hoặc mã workload nội bộ | Tránh ghi claim chứa email, tên người hoặc dữ liệu không cần thiết |
| Audience | audience_id hoặc dịch vụ đích | Không ghi toàn bộ token để suy ra audience |
| Quyết định | policy_id, role_id, granted_scope, decision | Scope nên được chuẩn hóa, không ghi request tùy ý chưa lọc |
| Thời hạn | token_ttl_seconds, issued_at, expires_at | Chỉ ghi metadata thời gian, không ghi token |
| Nguồn | source_network, client_id, environment | Áp dụng phân quyền và chính sách dữ liệu cho IP/định danh nội bộ |
| Hệ thống đích | downstream_session_id, target_service, resource_id | Dùng mã tham chiếu để liên kết audit event |

Không phải trường nào cũng phù hợp với mọi tổ chức. Repository, branch, IP, workflow name và subject có thể tiết lộ cấu trúc nội bộ hoặc thông tin cá nhân. Hãy xác định mục đích, phân loại dữ liệu, thời hạn lưu và người được phép đọc trước khi thêm trường vào schema.

## 3. Thiết kế log theo allowlist

### Chỉ ghi những trường đã được định nghĩa

Thiết kế theo allowlist nghĩa là ứng dụng tạo log chỉ đưa ra những trường được phê duyệt. Không serialize toàn bộ request, response, object token, SDK context hoặc claim map rồi hy vọng một bộ lọc sẽ tìm đúng mọi bí mật.

Một schema sự kiện mẫu:

```json
{
  "event_type": "workload_token_exchange",
  "event_id": "evt-01JABC123",
  "timestamp": "2026-12-14T10:15:30Z",
  "outcome": "success",
  "issuer_id": "ci-oidc-primary",
  "subject_ref": "repo:payments:environment:production",
  "audience": "cloud-sts",
  "repository_id": "repo-4821",
  "workflow_ref": "payments/.github/workflows/release.yml@refs/heads/main",
  "workflow_run_id": "run-87421",
  "environment": "production",
  "client_id": "ci-workload-broker",
  "policy_id": "trust-prod-release-v4",
  "granted_role": "payments-prod-deployer",
  "granted_scope": ["deploy:payments-api"],
  "token_ttl_seconds": 600,
  "exchange_request_id": "sts-req-9137",
  "downstream_session_id": "session-2278"
}
```

Các giá trị trong ví dụ là metadata minh họa. Bản ghi không có trường token, Authorization header, chữ ký hoặc payload JWT đầy đủ. Trong môi trường thực tế, chỉ giữ subject, workflow_ref và repository_id khi các trường này thực sự cần thiết và được phân loại phù hợp.

### Tách request metadata khỏi credential

Khi gọi endpoint đổi token, ứng dụng thường có một object request chứa cả metadata và trường bí mật. Không truyền nguyên object đó cho logger. Hãy xây dựng một object log mới chỉ gồm trường allowlist:

```javascript
const auditEvent = {
  event_type: "workload_token_exchange",
  event_id: createEventId(),
  issuer_id: verifiedIssuerId,
  subject_ref: approvedSubjectReference,
  audience: requestedAudience,
  workflow_run_id: workflowRunId,
  policy_id: matchedPolicyId,
  outcome: exchangeSucceeded ? "success" : "denied",
  reason_code: normalizedReasonCode
};

logger.info(auditEvent);
```

Đây là pseudocode minh họa. Các biến subject, issuer và policy chỉ được đưa vào bản ghi sau khi được xác thực hoặc lấy từ nguồn control plane đáng tin cậy. Không thêm request object, response object hoặc token client vào auditEvent chỉ để tiện debug.

### Chuẩn hóa lỗi thành reason code

Thông báo lỗi từ thư viện, proxy hoặc endpoint có thể chứa URL đầy đủ, header, request body, claim hoặc một đoạn token. Thay vì log nguyên exception, hãy ánh xạ sang mã lỗi được kiểm soát, ví dụ:

| Reason code | Ý nghĩa | Hành động giám sát |
|---|---|---|
| issuer_not_trusted | Issuer không nằm trong trust policy | Kiểm tra nguồn phát hành và thay đổi cấu hình |
| audience_mismatch | Audience không đúng dịch vụ đích | Kiểm tra cấu hình workflow và yêu cầu đổi token |
| subject_not_allowed | Subject/ref/workflow không đáp ứng policy | Xác minh repository, branch và trigger |
| expired_assertion | Assertion hết hạn | Kiểm tra đồng hồ, thời gian chạy và retry |
| signature_invalid | Chữ ký không hợp lệ | Kiểm tra issuer, khóa ký và khả năng giả mạo |
| policy_denied | Policy từ chối cấp role/scope | Xem policy_id và request context đã lọc |
| provider_unavailable | STS hoặc identity provider không phản hồi | Theo dõi sự cố dịch vụ; không hạ mức kiểm soát |
| malformed_request | Request không đúng schema | Kiểm tra client và cấu hình tích hợp |

Giữ mã lỗi và thông tin kỹ thuật cần thiết để điều tra, nhưng loại bỏ token, secret, header và body nhạy cảm. Nếu cần lưu exception gốc cho phân tích sâu, hãy dùng kho sự cố có quyền truy cập hạn chế và bộ lọc đã kiểm thử; mặc định không đưa exception thô vào log dùng chung.

## 4. Redaction trên toàn bộ đường đi của log

### Che dữ liệu tại nguồn trước khi log được tạo

Redaction ở dashboard hoặc giao diện xem log là quá muộn nếu dữ liệu thô đã được ghi vào file, gửi đến collector hoặc lưu trong APM. Ưu tiên không tạo bản ghi chứa token ngay từ ứng dụng. Sau đó áp dụng thêm lớp lọc tại các điểm trung gian để giảm nguy cơ do cấu hình sai hoặc thư viện bên thứ ba.

Các lớp cần kiểm tra:

1. Ứng dụng gọi token exchange và SDK.
2. HTTP client instrumentation và debug logging.
3. Reverse proxy, API gateway, ingress hoặc service mesh.
4. Runner log, shell trace và process diagnostics.
5. OpenTelemetry collector, log forwarder và APM agent.
6. Hệ thống SIEM, data lake, object storage và bản sao lưu.
7. Ticket, alert, chat notification và báo cáo tự động.

### Những trường phải loại bỏ hoặc che

Tạo danh sách trường nhạy cảm bao gồm cả tên chuẩn và biến thể theo nhà cung cấp:

- Header: Authorization, Proxy-Authorization, Cookie và Set-Cookie.
- Body: assertion, subject_token, client_assertion, client_secret, access_token, refresh_token, id_token và các trường credential tương đương.
- JWT: toàn bộ chuỗi token, signature và payload chưa được lọc.
- URL: query parameter có chứa code, token, state hoặc credential.
- Debug context: object request/response, environment dump, SDK request context và exception có dữ liệu nhạy cảm.

Tên trường thay đổi theo giao thức và thư viện. Không chỉ dựa vào một danh sách regex. Hãy kiểm tra schema request/response thực tế và xác định mọi nơi token có thể xuất hiện.

### Tránh log body và header ở chế độ debug

Không bật log toàn bộ HTTP request/response trong production cho endpoint đổi token. Nếu cần debug kết nối, chỉ ghi method, hostname đã chuẩn hóa, path không chứa query nhạy cảm, status code, thời gian xử lý và request ID. Không ghi Authorization header hoặc body.

Nếu một SDK cho phép log wire-level, đặt mức log thấp nhất cần thiết và kiểm tra các tùy chọn redact headers/body. Cấu hình phải được quản lý như code và có test tự động; không dựa vào thao tác thủ công trên dashboard.

### Cẩn trọng với shell và runner

Token có thể lọt vào log qua:

- Shell tracing hoặc lệnh echo biến môi trường.
- Tham số command line mà process listing hoặc diagnostic thu thập được.
- Dump toàn bộ environment khi job lỗi.
- Core dump, crash report hoặc debug bundle.
- Tệp tạm và artifact được tải lên sau job.

Không truyền token qua command line nếu có thể dùng input channel an toàn hơn. Tắt shell tracing quanh đoạn xử lý credential. Không in object cấu hình có chứa token. Giới hạn quyền đọc workspace và xóa tệp tạm khi hoàn tất; không upload chúng như artifact debug.

## 5. Theo dõi mà không dùng token làm khóa tương quan

### Dùng ID do hệ thống cấp

Cách liên kết an toàn nhất là dùng các ID không phải bí mật do từng hệ thống phát hành:

- CI workflow run ID và job ID.
- Identity provider hoặc STS request ID.
- Cloud session ID hoặc principal session name.
- Trace ID và span ID.
- Artifact digest, release ID và deployment ID.
- Correlation ID được tạo riêng cho lần chạy.

Truyền correlation ID qua metadata được hỗ trợ, không chèn token vào tên session hoặc tag. Đảm bảo ID không thể được dùng như credential và không chứa dữ liệu bí mật.

### Liên kết đổi token với hoạt động tài nguyên

Một bản ghi đổi token có thể ghi role được cấp và downstream session ID. Audit log của cloud sau đó ghi session/principal đã thực hiện hành động. Dùng session ID, request ID hoặc principal reference để nối hai sự kiện.

Ví dụ chuỗi điều tra:

1. CI run run-87421 bắt đầu từ commit SHA cụ thể.
2. Job deploy yêu cầu đổi token với issuer và audience đã cấu hình.
3. STS tạo exchange request sts-req-9137, áp dụng policy trust-prod-release-v4 và cấp role payments-prod-deployer.
4. STS gắn session reference session-2278 vào credential ngắn hạn.
5. Cloud audit log ghi session đó cập nhật dịch vụ payments-api.
6. Deployment record liên kết thay đổi với artifact digest đã được kiểm chứng.

Các mã trên chỉ là ví dụ. Không cần lưu token để nối các sự kiện; cần cấu hình hệ thống cấp token và hệ thống đích ghi cùng một session hoặc correlation reference.

### Fingerprint token chỉ là lựa chọn ngoại lệ

Trong một số hệ thống, đội vận hành có thể cần phát hiện cùng một token xuất hiện nhiều lần. Nếu nhà cung cấp đã có request ID, token ID hoặc session reference, hãy ưu tiên các mã đó. Không tự tạo fingerprint từ token bằng SHA-256 thuần rồi đưa vào log chung.

Nếu thật sự cần fingerprint để phát hiện tái sử dụng, dùng HMAC với khóa chuyên dụng chỉ dành cho mục đích này, không dùng chung khóa ký hoặc khóa ứng dụng. Chỉ lưu fingerprint rút gọn, giới hạn quyền đọc, xác định thời hạn và phạm vi tương quan; không cho phép fingerprint được chấp nhận như token hoặc credential. Việc tạo fingerprint phải được đánh giá bảo mật riêng và không thay thế việc không log token thô.

## 6. Schema và ví dụ log an toàn

### Bản ghi thành công

```json
{
  "event_type": "workload_token_exchange",
  "timestamp": "2026-12-14T10:15:30Z",
  "outcome": "success",
  "issuer_id": "ci-oidc-primary",
  "audience": "cloud-sts",
  "subject_ref": "repo:payments:environment:production",
  "workflow_run_id": "run-87421",
  "exchange_request_id": "sts-req-9137",
  "policy_id": "trust-prod-release-v4",
  "granted_role": "payments-prod-deployer",
  "token_ttl_seconds": 600
}
```

Bản ghi chỉ cho biết hệ thống đã cấp quyền cho workload nào, theo policy nào và thời hạn bao lâu. Nó không chứa token được gửi đến STS hoặc token STS trả về.

### Bản ghi bị từ chối

```json
{
  "event_type": "workload_token_exchange",
  "timestamp": "2026-12-14T10:17:02Z",
  "outcome": "denied",
  "issuer_id": "ci-oidc-primary",
  "audience": "cloud-sts",
  "subject_ref": "repo:payments:ref:refs/heads/feature",
  "workflow_run_id": "run-87433",
  "exchange_request_id": "sts-req-9142",
  "policy_id": "trust-prod-release-v4",
  "reason_code": "subject_not_allowed"
}
```

Bản ghi từ chối giúp phát hiện workflow hoặc ref không đáp ứng trust policy. Nếu subject chứa tên người, email hoặc dữ liệu nội bộ không cần thiết, thay bằng subject reference đã chuẩn hóa hoặc mã workload.

### Bản ghi sử dụng credential

```json
{
  "event_type": "cloud_api_call",
  "timestamp": "2026-12-14T10:16:04Z",
  "principal_session_id": "session-2278",
  "workflow_run_id": "run-87421",
  "service": "deployment-api",
  "action": "UpdateService",
  "resource_id": "payments-api-production",
  "outcome": "success",
  "request_id": "cloud-req-5519"
}
```

Bản ghi này thuộc audit log của dịch vụ đích. Khi cùng có workflow_run_id hoặc principal_session_id, nhóm điều tra có thể nối hoạt động sử dụng credential với lần đổi token mà không phải đọc token.

## 7. Giám sát bất thường trong hoạt động đổi token

Giám sát nên tập trung vào quyết định cấp quyền và hành vi workload, không dựa trên việc lưu nội dung credential.

### Những tín hiệu cần theo dõi

- Tăng đột biến số lần đổi token thành công hoặc bị từ chối.
- Issuer mới, issuer không nằm trong danh sách tin cậy hoặc issuer thay đổi ngoài lịch bảo trì.
- Audience không đúng dịch vụ dự kiến hoặc một workload yêu cầu nhiều audience bất thường.
- Subject, repository, ref, workflow hoặc environment không khớp trust policy.
- Một job build/test yêu cầu role deploy production.
- Token được cấp với thời hạn dài hơn chính sách hoặc scope rộng hơn nhu cầu.
- Cùng một workload tạo nhiều session song song ngoài mức thông thường.
- Lần đổi token đến từ runner group, vùng mạng hoặc thời điểm không phù hợp với lịch sử.
- Credential ngắn hạn được sử dụng sau khi run kết thúc hoặc từ principal/session không liên kết được với một run hợp lệ.
- Một role production được sử dụng bởi repository hoặc workflow không thuộc owner đã phê duyệt.

Một tín hiệu đơn lẻ có thể là thay đổi vận hành hợp lệ. Kết hợp issuer, subject, audience, policy, role, source context và hành động downstream để giảm cảnh báo sai. Với thay đổi hợp lệ, hãy cập nhật trust policy và baseline qua quy trình review có kiểm soát.

### Ví dụ logic cảnh báo

| Điều kiện | Mức độ cần xem xét | Hành động |
|---|---|---|
| Job từ nhánh feature nhận role production | Cao | Từ chối cấp role và cảnh báo owner |
| Audience khác audience được phê duyệt | Cao | Từ chối exchange, kiểm tra cấu hình client |
| Nhiều lần denied từ cùng subject trong thời gian ngắn | Trung bình/Cao | Kiểm tra lỗi cấu hình hoặc thử truy cập trái phép |
| Role được cấp có scope vượt policy | Cao | Chặn cấp quyền, rà soát trust policy |
| Token session được dùng sau run hoặc sau thời hạn mong đợi | Cao | Kiểm tra thời hạn, revoke session nếu hỗ trợ |
| Volume exchange tăng đột biến ở một runner group | Trung bình/Cao | Kiểm tra vòng lặp retry, runner bị xâm nhập hoặc workflow bất thường |
| Exchange thành công nhưng không có downstream activity | Thấp/Trung bình | Kiểm tra job bị dừng, token bị cấp thừa hoặc log downstream thiếu |

Không tạo cảnh báo bằng cách ghi token vào truy vấn hoặc gửi token qua hệ thống ticket. Alert nên chứa event ID, request ID, principal reference, reason code và liên kết đến bản ghi audit có kiểm soát quyền.

## 8. Bảo vệ log như một tài sản bảo mật

### Quyền truy cập và lưu trữ

Log đổi token chứa metadata về repository, workflow, môi trường, role và hoạt động triển khai. Dù không có token, đây vẫn là thông tin nhạy cảm. Áp dụng:

- Phân quyền theo vai trò; chỉ nhóm cần điều tra hoặc vận hành được xem chi tiết.
- Tách quyền ghi log khỏi quyền quản trị pipeline và triển khai.
- Lưu ở hệ thống tập trung, append-only hoặc storage có cơ chế chống sửa đổi.
- Mã hóa khi truyền và khi lưu.
- Giới hạn thời gian lưu theo yêu cầu kiểm toán, pháp lý và vận hành.
- Theo dõi truy cập, export và thay đổi retention policy.
- Bảo vệ bản sao lưu và bản xuất dữ liệu với cùng mức kiểm soát.

Không cho workload đang được giám sát có quyền sửa hoặc xóa audit log của chính nó. Log cần được chuyển ra ngoài runner và hệ thống đích với quyền ghi riêng.

### Phân loại và tối thiểu hóa dữ liệu

Không đưa tất cả claim vào log chỉ vì chúng có sẵn. Xem xét liệu có cần lưu email, tên người dùng, nhóm, IP, tên nhánh hoặc tên repository đầy đủ hay không. Nếu chỉ cần xác định một workload, có thể dùng repository ID hoặc subject reference đã chuẩn hóa. Nếu cần điều tra chi tiết, giới hạn trường đầy đủ cho nhóm có quyền phù hợp và đặt thời hạn lưu.

Không dùng token, claim nhạy cảm hoặc nội dung secret làm label của metric. Label có độ cardinality cao cũng làm tăng chi phí và có thể vô tình phát tán dữ liệu qua dashboard hoặc hệ thống phân tích.

### Bảo vệ đường truyền log

- Dùng TLS và xác thực giữa ứng dụng, collector và backend.
- Hạn chế quyền ghi theo workload hoặc nhóm runner.
- Kiểm tra collector không lưu raw request body hoặc Authorization header.
- Kiểm tra retry queue, disk buffer và dead-letter queue không giữ dữ liệu nhạy cảm.
- Bảo vệ export, snapshot và bản sao log.
- Ghi audit event khi ai đó truy cập hoặc tải log chứa metadata đặc quyền.

## 9. Kiểm thử việc không làm lộ token

Không thể chỉ đọc cấu hình redaction rồi kết luận an toàn. Cần chứng minh bằng kiểm thử.

### Kiểm thử các đường log

Tạo token giả lập trong môi trường kiểm thử và xác nhận nó không xuất hiện trong:

- Application log.
- HTTP client debug log.
- Reverse proxy và API gateway access/error log.
- Runner stdout/stderr và shell trace.
- OpenTelemetry span, event và baggage.
- APM error report và exception tracking.
- SIEM, log archive, object storage và bản sao lưu.
- Alert, ticket, chat notification và báo cáo build.

Dùng token giả có marker duy nhất để tìm kiếm, không dùng token production. Kiểm tra cả trường hợp exchange thành công, bị từ chối, timeout, retry, exception và runner bị hủy.

### Kiểm thử redaction và allowlist

- Gửi request có header Authorization giả lập và xác nhận header không xuất hiện trong log.
- Đưa các trường assertion, subject_token, client_secret và access_token giả vào body thử nghiệm; xác nhận chúng bị loại bỏ.
- Tạo exception chứa dữ liệu giả nhạy cảm để kiểm tra logger có serialize exception hoặc request context hay không.
- Kiểm tra shell tracing, environment dump và debug mode không được bật trong job xử lý credential.
- Xác nhận schema log chỉ chấp nhận trường allowlist; trường mới không được tự động ghi ra.
- Kiểm tra collector, retry buffer và bản export không giữ bản raw trước khi redaction.

### Tiêu chí chấp nhận

Một kiểm thử đạt khi:

1. Token giả không xuất hiện ở bất kỳ log/trace/metric/artifact nào.
2. Sự kiện đổi token vẫn có event ID, request ID, principal reference, audience, policy, outcome và reason code cần thiết.
3. Có thể liên kết exchange với cloud audit event và workflow run.
4. Các trường nhạy cảm được phân loại, phân quyền và áp dụng retention.
5. Kiểm thử lặp lại được trong CI khi logger, SDK, proxy hoặc collector thay đổi.

## 10. Quy trình ứng phó khi token xuất hiện trong log

Nếu phát hiện token hoặc secret trong log, không chỉ xóa dòng log khỏi giao diện. Bản ghi có thể còn trong index, archive, bản sao lưu, APM, cache, ticket hoặc export.

1. **Xác định loại credential:** assertion, access token, refresh token, client secret hay token session; xác định issuer, audience, scope và thời hạn nếu có thể từ nguồn xác thực an toàn.
2. **Ngăn sử dụng tiếp:** thu hồi token/session nếu nền tảng hỗ trợ; vô hiệu hóa hoặc xoay vòng credential dài hạn liên quan; thu hẹp trust policy nếu cần.
3. **Giới hạn truy cập log:** hạn chế quyền đọc và export, cô lập bản ghi bị ảnh hưởng, giữ bằng chứng phục vụ điều tra theo quy trình.
4. **Xác định phạm vi:** tìm tất cả bản sao ở collector, SIEM, APM, archive, backup, ticket và thông báo.
5. **Điều tra hoạt động:** đối chiếu request ID, principal, session và cloud audit log để xác định token có bị sử dụng hay không.
6. **Xử lý dữ liệu lưu:** xóa hoặc che bản sao theo quy trình retention và pháp lý; xác minh cả bản sao lưu và bản export.
7. **Sửa nguồn gây lộ:** tắt raw logging, bổ sung allowlist/redaction và loại bỏ dữ liệu nhạy cảm khỏi exception handler.
8. **Kiểm thử lại:** dùng token giả để chứng minh mọi đường log đã được xử lý trước khi khôi phục luồng phát hành.
9. **Ghi nhận sự cố:** lưu timeline, credential bị ảnh hưởng, phạm vi truy cập, hành động thu hồi và biện pháp phòng ngừa.

Không dán token vào ticket hoặc gửi qua chat để nhờ người khác kiểm tra. Dùng event ID, request ID và metadata đã lọc để điều phối xử lý.

## 11. Checklist review giám sát đổi token

- [ ] Đã mô tả luồng assertion → STS/token exchange → credential ngắn hạn → API đích.
- [ ] Không ghi raw JWT, assertion, access token, refresh token, client secret, chữ ký hoặc Authorization header.
- [ ] Không serialize toàn bộ request/response, JWT payload, SDK context hoặc exception thô.
- [ ] Log được tạo theo allowlist với event ID, request ID, issuer, subject reference, audience, policy, outcome và reason code phù hợp.
- [ ] Claim nhạy cảm và dữ liệu cá nhân được tối thiểu hóa, phân loại và giới hạn quyền truy cập.
- [ ] Redaction được thực hiện ở nguồn và được kiểm tra thêm ở proxy, collector, APM và backend.
- [ ] Không bật shell tracing, environment dump hoặc HTTP body debug trong job xử lý credential.
- [ ] Exchange event được liên kết với workflow run, principal/session và cloud audit event bằng ID không phải bí mật.
- [ ] Không dùng token thô hoặc hash token không có khóa làm correlation key.
- [ ] Log được mã hóa, append-only hoặc chống sửa đổi, có retention và audit truy cập.
- [ ] Có cảnh báo cho issuer/audience/subject bất thường, role/scope quá rộng và exchange volume bất thường.
- [ ] Đã kiểm thử token giả trên cả success, denied, timeout, retry, exception và cancellation.
- [ ] Có quy trình thu hồi, khoanh vùng, điều tra và xử lý bản sao nếu token lọt vào log.

Giám sát đổi token an toàn phải trả lời được workload nào đã yêu cầu quyền, hệ thống nào đã quyết định, policy nào được áp dụng, principal nào được cấp và tài nguyên nào đã được truy cập. Những câu trả lời đó đến từ metadata đã xác minh và audit event có thể liên kết. Token là bí mật xác thực; không cần lưu nó để hiểu hoặc kiểm toán hoạt động của pipeline.
