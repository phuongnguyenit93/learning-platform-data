# Bảo vệ thông tin xác thực và quyền gửi thông báo

Trong **DEVOPS_ALERTING_STRATEGY**, hệ thống cảnh báo thường gửi notification qua webhook, email, chat hoặc nền tảng on-call. Mỗi kênh đều cần một danh tính gửi và quyền truy cập phù hợp. Nếu token, mật khẩu hoặc khóa ký bị lộ, người ngoài có thể giả mạo page, gửi thông tin sai lệch, spam kênh vận hành hoặc truy cập dữ liệu sự cố. Nếu quyền gửi quá rộng, một thành phần giám sát bị xâm nhập có thể gây ảnh hưởng tới nhiều hệ thống khác.

Mục tiêu là bảo vệ toàn bộ chuỗi gửi thông báo: **danh tính của sender → nơi lưu credential → quyền được cấp → kết nối bảo mật → xác minh bên nhận → theo dõi và thu hồi**. Chỉ cấp quyền tối thiểu cần để gửi đúng loại thông báo tới đúng đích; lưu bí mật trong hệ thống quản lý secret; có thể xoay vòng và thu hồi credential mà không làm mất khả năng cảnh báo.

## 1. Xác định những thông tin nào cần được bảo vệ

Credential không chỉ là mật khẩu. Trong hệ thống notification, các dữ liệu sau cần được xem là bí mật hoặc thông tin nhạy cảm:

| Loại dữ liệu | Ví dụ | Rủi ro khi bị lộ |
|---|---|---|
| API token/bearer token | Token gửi message tới chat hoặc pager API | Kẻ xấu có thể gửi notification giả hoặc sử dụng quota của tổ chức |
| Webhook URL có secret | URL webhook chứa token trong path hoặc query | Bất kỳ ai có URL có thể gửi message tới kênh nhận |
| Username/password | Tài khoản SMTP hoặc HTTP basic authentication | Truy cập trái phép vào relay hoặc receiver |
| Private key/certificate | Khóa client cho mutual TLS | Giả mạo sender hoặc truy cập endpoint được bảo vệ bằng chứng thư |
| HMAC signing key | Secret ký payload webhook | Giả mạo request nếu bên nhận không thể phân biệt chữ ký hợp lệ |
| OAuth client secret/refresh token | Credential để lấy access token | Có thể cấp hoặc duy trì quyền truy cập ngoài dự kiến |
| Recovery/admin credential | Tài khoản quản trị kênh notification | Thay đổi thành viên, quyền, cấu hình hoặc xóa lịch sử |

Ngoài credential, nội dung notification cũng có thể chứa dữ liệu nhạy cảm như tên khách hàng, email, tenant ID, URL nội bộ, stack trace hoặc thông tin giao dịch. Cần bảo vệ cả nội dung và quyền xem kênh, không chỉ token gửi.

## 2. Dùng danh tính sender riêng cho từng mục đích

Không nên dùng một tài khoản quản trị chung cho mọi thành phần gửi thông báo. Hãy tạo danh tính kỹ thuật riêng theo môi trường, dịch vụ hoặc loại tích hợp khi việc tách biệt giúp giới hạn phạm vi sự cố.

Ví dụ:

- `alertmanager-production`: gửi page từ Alertmanager production tới receiver đã được phê duyệt.
- `alertmanager-staging`: gửi notification thử nghiệm tới kênh staging.
- `synthetic-monitor`: gửi cảnh báo từ hệ thống kiểm tra tổng hợp.
- `incident-automation`: cập nhật trạng thái incident qua API với quyền giới hạn.

Một danh tính sender nên có owner rõ ràng, mục đích sử dụng, môi trường, thời hạn rà soát và người chịu trách nhiệm xoay vòng credential. Không dùng credential cá nhân của kỹ sư làm credential lâu dài cho dịch vụ; khi người đó đổi vai trò hoặc rời tổ chức, tích hợp có thể bị gián đoạn hoặc không thể thu hồi riêng.

Tách credential production và staging. Token staging không được phép gửi vào kênh production; token production không nên được sao chép sang laptop hoặc pipeline thử nghiệm. Việc phân tách này hạn chế tác động nếu môi trường thử nghiệm bị xâm nhập.

## 3. Áp dụng nguyên tắc quyền tối thiểu

Sender chỉ cần quyền thực hiện hành động đã định nghĩa. Ví dụ, một webhook chỉ gửi message vào một channel cụ thể thì không cần quyền quản trị workspace, thêm thành viên hoặc đọc toàn bộ lịch sử hội thoại.

| Nhu cầu | Quyền nên cấp | Quyền nên tránh nếu không cần |
|---|---|---|
| Gửi page tới một kênh on-call | Gửi message tới đúng kênh hoặc integration đích | Quản trị workspace, quản lý user hoặc đọc mọi channel |
| Gửi email cảnh báo | Gửi qua relay/domain được phép | Đăng nhập hộp thư cá nhân hoặc đọc email đến |
| Gọi webhook nội bộ | Gọi đúng endpoint, method và phạm vi API cần thiết | Quyền admin toàn bộ ứng dụng |
| Cập nhật incident | Tạo/cập nhật incident thuộc service được giao | Xóa incident, thay đổi chính sách tổ chức hoặc truy cập service khác |
| Kiểm tra tích hợp | Dùng credential staging hoặc test receiver | Dùng token production có quyền rộng |

Nếu nền tảng chỉ cung cấp scope rộng, hãy giảm rủi ro bằng cách dùng một integration riêng, giới hạn channel/endpoint ở phía receiver, đặt rate limit và theo dõi audit log. Ghi nhận ngoại lệ và thời điểm cần đánh giá lại.

Không cấp quyền gửi trực tiếp tới mọi channel nếu chỉ một đội cần nhận page. Quyền thành viên và quyền gửi message là hai lớp khác nhau; cần kiểm tra cả hai theo chính sách của nền tảng.

## 4. Lưu credential trong secret manager

Credential cần được lưu ở nơi có kiểm soát truy cập, mã hóa, audit và hỗ trợ xoay vòng. Các lựa chọn thường gặp gồm secret manager của cloud, vault nội bộ hoặc cơ chế secret store do nền tảng triển khai cung cấp.

Không đặt token hoặc mật khẩu trực tiếp trong:

- Git repository, file YAML/JSON được commit hoặc ví dụ cấu hình dùng chung.
- Annotation của alert, notification template, label hoặc URL dashboard.
- Script shell, command line argument, notebook hoặc tài liệu hướng dẫn.
- Log, trace, crash dump, ảnh chụp màn hình hoặc ticket công khai.
- Biến môi trường được in ra trong log hoặc hiển thị trong trang debug.

Với Kubernetes, có thể mount secret thành file chỉ đọc trong pod hoặc dùng external secrets operator để đồng bộ từ secret manager. Không commit manifest chứa giá trị secret thật; dữ liệu base64 trong Kubernetes Secret không phải cơ chế mã hóa bí mật ở Git.

Ví dụ tham chiếu credential qua file trong cấu hình Alertmanager:

```yaml
receivers:
- name: incident-webhook
  webhook_configs:
  - url: "https://notify.example.invalid/api/alerts"
    http_config:
      authorization:
        type: Bearer
        credentials_file: /etc/alertmanager/secrets/notification-token
    send_resolved: true
```

Đây là ví dụ cấu hình minh họa; xác nhận phiên bản Alertmanager đang dùng hỗ trợ trường `credentials_file` trong HTTP config và bảo đảm file được mount từ secret manager với quyền đọc tối thiểu. URL ở ví dụ không chứa credential. Không thay `credentials_file` bằng token thật trong repository.

Nếu nền tảng yêu cầu webhook URL chứa secret, hãy lưu toàn bộ URL trong secret manager và inject lúc runtime. Không ghi URL đầy đủ vào log hoặc thông báo lỗi; chỉ hiển thị tên secret hoặc một định danh đã che.

## 5. Bảo vệ kết nối và xác minh bên nhận

Credential được lưu an toàn vẫn có thể bị đánh cắp nếu truyền qua kết nối không bảo mật hoặc gửi tới endpoint giả mạo.

- **TLS:** dùng HTTPS với xác minh chứng thư máy chủ; không tắt certificate verification để khắc phục lỗi tạm thời.
- **mTLS khi phù hợp:** dùng client certificate để xác thực sender với receiver trong mạng nội bộ hoặc tích hợp có yêu cầu cao.
- **HMAC signature:** ký payload webhook bằng secret dùng chung; bên nhận xác minh chữ ký và timestamp trước khi xử lý.
- **Chống replay:** dùng timestamp, nonce hoặc event ID và giới hạn thời gian chấp nhận request lặp.
- **Allowlist:** giới hạn endpoint, network path hoặc IP nguồn nếu nền tảng hỗ trợ và địa chỉ nguồn ổn định.
- **Timeout/retry:** đặt timeout hợp lý, retry có giới hạn và backoff; tránh retry vô hạn tạo tải hoặc gửi message trùng.

Webhook receiver nên xác minh chữ ký trên raw request body theo thuật toán và định dạng đã thống nhất. So sánh chữ ký theo cách constant-time nếu thư viện hỗ trợ; kiểm tra timestamp để từ chối payload quá cũ. Không tự thiết kế thuật toán mật mã riêng.

Khi nhận notification, hệ thống đích cũng cần xác thực và phân quyền. Một endpoint chỉ kiểm tra rằng request đến từ mạng nội bộ là chưa đủ nếu nhiều workload có thể gọi endpoint đó.

## 6. Phân quyền truy cập kênh nhận

Kênh notification có thể chứa thông tin về sự cố, hạ tầng, khách hàng hoặc dữ liệu vận hành. Hãy giới hạn người có thể xem, gửi, quản lý integration và thay đổi thành viên.

Phân biệt các vai trò:

- **Sender/service identity:** chỉ được gửi thông báo theo scope đã cấp.
- **On-call responder:** được xem notification, ACK và cập nhật incident trong phạm vi trách nhiệm.
- **Channel owner:** quản lý thành viên, quyền truy cập và cấu hình kênh.
- **Platform/security administrator:** quản lý integration hoặc policy ở cấp nền tảng khi cần.

Không cấp quyền quản trị channel cho toàn bộ người nhận page. Không để người ngoài đội sở hữu dịch vụ xem kênh chứa dữ liệu sự cố nếu không có lý do nghiệp vụ. Rà soát thành viên khi nhân sự chuyển đội, nghỉ việc hoặc thay đổi phạm vi hỗ trợ.

Nếu dùng email distribution list, bảo đảm danh sách có owner, quy trình thêm/xóa thành viên và kiểm tra địa chỉ ngoài tổ chức. Nếu dùng chat channel, kiểm tra guest/external users, quyền tạo webhook và khả năng export lịch sử.

## 7. Bảo vệ nội dung notification và log

Notification cần đủ thông tin để xử lý nhưng không nên chứa dữ liệu nhạy cảm không cần thiết.

- Dùng service name, severity, region, metric summary và liên kết tới hệ thống nội bộ có kiểm soát quyền.
- Không đưa password, token, private key, session cookie hoặc URL có secret vào message.
- Tránh đưa dữ liệu cá nhân, nội dung request, payload thanh toán hoặc thông tin xác thực người dùng vào chat/email.
- Che credential trong log; không log header `Authorization`, cookie hoặc toàn bộ webhook URL.
- Khi ghi lỗi gửi notification, ghi tên receiver, HTTP status, correlation ID và thời điểm; loại bỏ body/header có thể chứa secret.
- Đặt thời hạn lưu giữ và quyền truy cập cho lịch sử notification phù hợp với chính sách dữ liệu.

Ví dụ log an toàn:

```text
timestamp=2026-12-01T10:20:00Z
receiver=incident-webhook
delivery_id=evt-7f31
http_status=401
credential_ref=secret/alerting/production/webhook-token
token_value=[REDACTED]
```

Log này cho biết receiver trả 401 và secret reference nào được dùng, nhưng không tiết lộ giá trị token. Tránh ghi nội dung payload nếu payload có thể chứa dữ liệu người dùng.

## 8. Xoay vòng và thu hồi credential

Credential cần có vòng đời được quản lý. Quy trình xoay vòng nên bao gồm chuẩn bị, triển khai, xác minh và thu hồi:

1. **Inventory:** xác định credential, sender, receiver, môi trường, owner và nơi đang sử dụng.
2. **Tạo credential mới:** tạo token/certificate mới với cùng scope tối thiểu; ghi nhận ngày tạo và ngày hết hạn nếu có.
3. **Cập nhật secret store:** lưu giá trị mới vào secret manager và phân phối tới workload được phép.
4. **Triển khai an toàn:** cập nhật pod/process hoặc reload cấu hình theo cơ chế được hỗ trợ; tránh ghi secret ra log.
5. **Kiểm thử delivery:** gửi test notification tới receiver thử nghiệm hoặc kênh đã phê duyệt; xác minh tới nơi nhận cuối.
6. **Theo dõi:** kiểm tra lỗi 401/403, timeout, rate limit và notification bị thiếu trong thời gian chuyển tiếp.
7. **Thu hồi credential cũ:** chỉ thu hồi sau khi xác nhận sender mới hoạt động; không giữ token cũ vô thời hạn.
8. **Ghi audit:** lưu ai thực hiện, thời điểm, secret reference và kết quả; không lưu giá trị secret.

Nếu nền tảng hỗ trợ hai credential cùng tồn tại trong giai đoạn chuyển tiếp, dùng khoảng overlap ngắn có kiểm soát. Nếu chỉ cho phép một token, cần chuẩn bị cửa sổ thay đổi và phương án khôi phục để tránh mất cảnh báo.

### Khi nghi ngờ credential bị lộ

- Thu hồi hoặc vô hiệu hóa credential bị nghi ngờ theo quy trình incident.
- Tạo credential thay thế với scope tối thiểu.
- Kiểm tra audit log, message bất thường, thay đổi channel và các request gửi từ nguồn lạ.
- Xác định nơi secret xuất hiện: Git, CI log, shell history, ticket, chat hoặc artifact.
- Xóa hoặc hạn chế quyền truy cập bản sao bị lộ theo quy trình xử lý dữ liệu; việc xóa bản sao không thay thế thu hồi credential.
- Xác minh receiver và channel không bị thay đổi, thêm người nhận hoặc tạo integration trái phép.
- Ghi nhận incident và đánh giá xem có cần thông báo cho nhóm bảo mật hoặc chủ dữ liệu không.

Không chỉ xóa secret khỏi file rồi tiếp tục dùng token cũ. Một khi credential đã lộ, phải coi nó có thể đã bị sao chép và thu hồi theo phạm vi ảnh hưởng.

## 9. Quyền gửi notification và phân tách trách nhiệm

Một số hệ thống cho phép sender tạo message, sender sửa cấu hình receiver và administrator quản lý integration. Không nên gộp tất cả quyền này vào một service account.

Thiết kế phân quyền tham khảo:

| Vai trò | Quyền cần thiết | Không nên mặc định cấp |
|---|---|---|
| Alertmanager runtime | Gửi notification tới receiver đã cấu hình; đọc secret runtime cần dùng | Quản trị secret store hoặc quản lý thành viên channel |
| Người viết alert rule | Đề xuất/cập nhật rule qua quy trình review | Đọc giá trị credential production |
| On-call responder | Nhận page, ACK, cập nhật incident | Tạo token admin hoặc thay đổi receiver toàn cục |
| Secret owner | Tạo, xoay vòng, thu hồi secret theo policy | Quyền sửa nội dung alert tùy ý |
| Platform/security admin | Quản lý integration, policy và audit | Sử dụng credential admin làm sender thường trực |

Áp dụng separation of duties cho thay đổi có rủi ro cao: người tạo integration không nhất thiết là người phê duyệt; người viết rule không cần biết token của receiver; người trực không cần quyền quản trị workspace để ACK page.

## 10. Theo dõi và phát hiện lạm dụng

Theo dõi cả hoạt động xác thực và hành vi gửi:

- Số lượng notification theo sender, receiver, service và thời gian.
- Tỷ lệ HTTP 401/403, 429, timeout và lỗi TLS.
- Lượng message tăng đột biến hoặc gửi tới channel ngoài danh sách.
- Thay đổi quyền sender, thành viên channel, webhook, token và lịch trực.
- Credential sắp hết hạn hoặc chưa được xoay vòng theo policy.
- Request từ IP/network không mong đợi nếu có thể ghi nhận an toàn.
- Notification có nội dung bất thường, link đáng ngờ hoặc yêu cầu cung cấp credential.

Đặt ngưỡng phát hiện lạm dụng nhưng tránh tạo thêm notification gây nhiễu. Các cảnh báo bảo mật về credential hoặc thay đổi quyền cần có route tới đội sở hữu security/platform và một kênh độc lập với integration đang được giám sát.

## 11. Ví dụ triển khai trên Kubernetes

Một mô hình tham khảo là lấy credential từ secret manager, đồng bộ vào Kubernetes Secret hoặc CSI volume, rồi mount read-only cho Alertmanager. Secret chỉ được cấp cho service account và namespace cần thiết.

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: alertmanager
  namespace: monitoring
spec:
  serviceAccountName: alertmanager-runtime
  containers:
  - name: alertmanager
    image: prom/alertmanager:PINNED_VERSION
    volumeMounts:
    - name: notification-credentials
      mountPath: /etc/alertmanager/secrets
      readOnly: true
  volumes:
  - name: notification-credentials
    secret:
      secretName: alertmanager-notification
      defaultMode: 0440
```

Đây là ví dụ cấu trúc để minh họa mount read-only; trong production cần dùng image version được phê duyệt, quản lý secret qua external secret manager/CSI nếu có, cấu hình UID/GID và quyền file phù hợp, đồng thời giới hạn RBAC để chỉ workload cần thiết có thể đọc Secret. Không đưa giá trị token vào manifest hoặc commit Secret có dữ liệu thật lên Git.

Kubernetes Secret được mã hóa ở trạng thái lưu trữ chỉ khi cluster được cấu hình encryption at rest; mặc định base64 chỉ là encoding. Bảo vệ quyền đọc API, etcd, backup và log của control plane theo cùng mức độ nhạy cảm.

## 12. Kiểm thử bảo mật và khả năng gửi

Trước khi bật receiver production, kiểm tra:

- [ ] Mỗi integration dùng danh tính sender riêng và có owner.
- [ ] Credential được lấy từ secret manager hoặc secret volume; không nằm trong Git/config/log.
- [ ] Scope chỉ cho phép gửi tới endpoint/channel cần thiết.
- [ ] Sender không có quyền quản trị workspace hoặc đọc dữ liệu không cần thiết.
- [ ] TLS certificate được xác minh; không bỏ qua lỗi xác thực.
- [ ] Webhook signature hoặc cơ chế xác thực phía receiver được kiểm tra nếu có.
- [ ] Receiver từ chối token sai, hết hạn hoặc không đủ scope.
- [ ] Log che token, authorization header, cookie và URL có secret.
- [ ] Test notification tới đúng kênh, đúng môi trường và không gửi dữ liệu nhạy cảm.
- [ ] Quy trình xoay vòng và thu hồi đã được diễn tập.
- [ ] Có cảnh báo khi credential hết hạn, bị thu hồi hoặc delivery thất bại.
- [ ] Có kênh fallback độc lập nếu receiver chính không gửi được page.

Nên kiểm thử cả failure mode: token hết hạn, token thiếu quyền, endpoint trả 401/403, receiver trả 429, chứng thư TLS hết hạn, secret volume không mount được và webhook timeout. Xác nhận lỗi được ghi nhận mà không lộ credential; page quan trọng phải có đường dự phòng.

## 13. Checklist vận hành định kỳ

Hàng tháng hoặc theo chu kỳ quản trị truy cập, rà soát:

- [ ] Credential còn được sử dụng và có owner đang hoạt động.
- [ ] Scope và quyền gửi vẫn ở mức tối thiểu.
- [ ] Thành viên channel và quyền quản trị đúng với trách nhiệm hiện tại.
- [ ] Không còn token của người đã rời đội hoặc integration cũ.
- [ ] Secret sắp hết hạn có kế hoạch xoay vòng.
- [ ] Endpoint receiver và TLS certificate còn hợp lệ.
- [ ] Audit log không có hành vi gửi hoặc thay đổi quyền bất thường.
- [ ] Các receiver production và staging được tách biệt.
- [ ] Kênh fallback vẫn hoạt động và có người theo dõi.
- [ ] Runbook xử lý credential lộ và delivery failure còn chính xác.

Một hệ thống notification an toàn cần bảo đảm cả tính bí mật lẫn tính sẵn sàng. Credential được bảo vệ nhưng hết hạn mà không có cảnh báo sẽ làm mất page; credential luôn hoạt động nhưng có quyền quá rộng lại tạo rủi ro giả mạo và lạm dụng. Khi danh tính sender được tách riêng, quyền được giới hạn, secret có vòng đời rõ ràng và đường gửi được kiểm thử, đội vận hành có thể tin cậy kênh thông báo mà không mở rộng quyền truy cập quá mức.
