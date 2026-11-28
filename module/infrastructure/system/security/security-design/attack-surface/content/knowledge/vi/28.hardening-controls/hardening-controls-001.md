# Thiết lập mặc định an toàn

> Chương: Hardening controls  
> Đề bài: Secure default

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích secure default và mối liên hệ với nguyên tắc fail-safe, deny by default và least privilege.
- Nhận diện các giá trị mặc định rủi ro trong ứng dụng, hệ điều hành, cloud, container, database, mạng và thiết bị.
- Thiết kế baseline cấu hình an toàn cho môi trường và vai trò triển khai khác nhau.
- Loại bỏ tài khoản, mật khẩu, dịch vụ, cổng, quyền và tính năng không cần thiết khỏi cấu hình ban đầu.
- Quản lý cấu hình mặc định bằng code, version control, policy và quy trình thay đổi.
- Kiểm thử trạng thái mặc định khi cài mới, nâng cấp, khôi phục và tạo tài nguyên tự động.
- Phát hiện configuration drift và xử lý ngoại lệ có thời hạn, owner và bằng chứng.

## 1. Secure default là gì?

Secure default (thiết lập mặc định an toàn) là nguyên tắc thiết kế và vận hành theo đó một hệ thống mới cài đặt, mới tạo hoặc chưa được cấu hình bổ sung sẽ ở trạng thái an toàn hợp lý. Người dùng và quản trị viên không phải nhớ thực hiện một danh sách dài các bước gia cố cơ bản trước khi hệ thống có thể bảo vệ dữ liệu.

Ví dụ, một dịch vụ mới nên từ chối request chưa xác thực, không công khai cổng quản trị, không cấp quyền quản trị cho tài khoản mặc định và không bật debug mode trong production. Một storage bucket mới nên ở chế độ private, mã hóa được bật theo baseline và chỉ principal được chỉ định mới có quyền truy cập.

Thiết lập mặc định an toàn giúp giảm rủi ro do quên cấu hình, triển khai vội, copy template cũ hoặc sử dụng tài nguyên mới mà chưa hoàn thành hardening. Nó đặc biệt quan trọng trong môi trường cloud và nền tảng tự động hóa, nơi hàng trăm tài nguyên có thể được tạo từ cùng một template.

Secure default không phải một cấu hình duy nhất phù hợp cho mọi môi trường. Giá trị mặc định cần phản ánh mục đích của thành phần, ranh giới tin cậy, dữ liệu được xử lý và khả năng vận hành. Một cấu hình có thể an toàn cho development nhưng không đủ cho production. Khi có nhu cầu mở quyền hoặc bật tính năng, thay đổi phải được thực hiện có chủ đích, có owner và có thể kiểm tra.

## 2. Các nguyên tắc nền tảng

### Deny by default

Từ chối truy cập nếu chưa có rule cho phép rõ ràng. Ví dụ, API yêu cầu xác thực và authorization cho mọi operation; network policy chỉ mở luồng đã khai báo; IAM không tự cấp quyền chỉ vì principal tồn tại.

Deny by default giảm khả năng một cấu hình thiếu rule vô tình mở quyền. Tuy nhiên, cần thiết kế exception rõ ràng cho health check, bootstrap, monitoring và các luồng bắt buộc.

### Fail-safe defaults

Khi hệ thống gặp lỗi hoặc không thể xác định quyền, lựa chọn mặc định phải bảo vệ tài nguyên. Ví dụ, nếu dịch vụ authorization không phản hồi, operation nhạy cảm nên bị từ chối thay vì cho phép tạm thời.

Fail-safe không có nghĩa mọi lỗi đều phải làm sập hệ thống. Cần phân biệt tác vụ nhạy cảm với chức năng an toàn có thể tiếp tục. Ví dụ, không thể xác minh quyền truy cập dữ liệu thì phải từ chối đọc dữ liệu; nhưng hệ thống có thể tiếp tục ghi metric không nhạy cảm vào buffer cục bộ theo giới hạn.

### Least privilege

Chỉ cấp quyền cần thiết cho principal, service và người dùng. Tài khoản mới không nên được cấp role quản trị; service mới không nên được đọc toàn bộ secret store hoặc mọi bucket.

### Secure by design

An toàn phải được đưa vào template, installer, image, API contract và pipeline ngay từ đầu. Không dựa vào bước thủ công cuối cùng để sửa một thiết kế mặc định không an toàn.

### Minimize attack surface

Tắt hoặc không cài đặt tính năng, service, protocol, port và endpoint không cần thiết. Thành phần không hoạt động sẽ có ít đường bị khai thác hơn và ít phải duy trì hơn.

### Transparency and usability

Cấu hình an toàn cần có tài liệu rõ ràng, thông báo dễ hiểu và quy trình mở quyền có kiểm soát. Nếu secure default làm workflow hợp lệ quá khó, người dùng có thể tìm cách vô hiệu hóa kiểm soát hoặc tạo ngoại lệ lâu dài.

## 3. Phân biệt default, baseline và exception

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Default | Giá trị ban đầu khi cài đặt hoặc tạo tài nguyên | Bucket private, debug off |
| Security baseline | Tập cấu hình tối thiểu được tổ chức phê duyệt | MFA bắt buộc, audit log bật, mã hóa storage |
| Hardened profile | Baseline nâng cao cho môi trường hoặc loại workload cụ thể | CIS-aligned server profile |
| Exception | Sai lệch được phê duyệt với lý do, owner và thời hạn | Mở cổng tạm thời cho migration |
| Drift | Cấu hình thực tế lệch khỏi baseline hoặc desired state | Security group bị thêm rule 0.0.0.0/0 |

Default thường là điểm xuất phát của sản phẩm hoặc nền tảng. Baseline là yêu cầu tổ chức áp dụng trên các hệ thống thuộc phạm vi. Một giá trị default tốt có thể chưa đáp ứng mọi yêu cầu baseline; ngược lại, baseline có thể đặt tiêu chuẩn cao hơn nhà cung cấp.

Không nhầm lẫn giữa giá trị mặc định của nhà cung cấp và cấu hình đã được tổ chức kiểm chứng. Khi dùng dịch vụ cloud hoặc image bên thứ ba, cần xác minh hành vi thực tế của phiên bản đang triển khai.

## 4. Xác định phạm vi và mức an toàn cần thiết

Trước khi thiết kế default, xác định:

- Thành phần nào được cài đặt hoặc tạo mới.
- Mục đích sử dụng và các chức năng bắt buộc.
- Loại dữ liệu được lưu, xử lý hoặc truyền.
- Người dùng, service và hệ thống có thể truy cập.
- Môi trường: local, development, test, staging, production.
- Trust boundary và đường kết nối.
- Yêu cầu availability, recovery và tương thích.
- Quy định, hợp đồng hoặc baseline nội bộ áp dụng.
- Ai sở hữu cấu hình và ai phê duyệt ngoại lệ.

Một server xử lý dữ liệu công khai có thể có baseline khác server lưu thông tin tài khoản. Tuy vậy, các nguyên tắc cơ bản như không dùng mật khẩu mặc định, không công khai quản trị và bật audit vẫn nên được áp dụng rộng rãi.

Đối với tài nguyên động, định nghĩa default ở nơi tạo ra tài nguyên: module Terraform, Helm chart, machine image, deployment template, account vending workflow hoặc service catalog. Nếu chỉ sửa từng instance, tài nguyên tạo mới sau này có thể quay lại cấu hình yếu.

## 5. Danh tính và xác thực mặc định

Identity là ranh giới bảo mật quan trọng. Các thiết lập ban đầu cần tránh credential và quyền dễ đoán hoặc dùng chung.

Thực hành:

- Không tạo mật khẩu mặc định chung cho mọi cài đặt.
- Không để tài khoản admin không có mật khẩu hoặc dùng password mẫu.
- Buộc thiết lập credential riêng trong bootstrap an toàn khi cần tài khoản khởi tạo.
- Yêu cầu MFA cho tài khoản quản trị và các thao tác nhạy cảm.
- Dùng danh tính riêng cho từng người và workload.
- Tắt hoặc khóa tài khoản demo, guest, anonymous và tài khoản không cần thiết.
- Không cấp quyền quản trị toàn cục cho user hoặc service mới.
- Dùng workload identity hoặc credential ngắn hạn thay cho secret dài hạn khi có thể.
- Cấu hình chính sách session, timeout và khóa tài khoản theo risk policy.
- Bảo vệ recovery code và phương thức khôi phục tài khoản.

Nếu sản phẩm cần tài khoản bootstrap, credential phải được tạo riêng cho từng deployment, chỉ hiển thị hoặc cung cấp qua kênh an toàn một lần, có thời hạn và buộc thay đổi trước khi sử dụng bình thường. Không nhúng một cặp username/password dùng chung trong image hoặc tài liệu.

Không dùng việc ẩn nút quản trị trên giao diện làm biện pháp authorization. Server phải kiểm tra quyền tại mỗi operation.

## 6. Authorization và quyền truy cập mặc định

Tài nguyên mới nên private hoặc restricted cho tới khi owner khai báo nhu cầu chia sẻ.

Ví dụ:

- Project hoặc workspace mới chỉ có owner và nhóm được chỉ định.
- Repository mới không public nếu chưa có quyết định công bố.
- Bucket hoặc object store mới chặn anonymous access.
- Database mới không mở kết nối từ mọi network.
- API mới yêu cầu authentication và authorization.
- Secret mới chỉ được đọc bởi principal cụ thể.
- Service account mới không tự động nhận quyền quản trị cluster hoặc cloud account.

Đối với role và permission, ưu tiên deny-by-default, allow-list theo resource và action. Tránh wildcard hoặc quyền kế thừa không rõ ràng. Kiểm tra cả quyền mặc định từ group, organization, folder, namespace và policy của nền tảng.

Ví dụ policy khái niệm:

```text
Default decision: DENY
Allow:
  principal: report-worker
  action: object.read
  resource: reports/daily/*
  condition: workload identity verified
Deny:
  anonymous access
  cross-tenant access
  unapproved administrative actions
```

Đây là ví dụ mô tả, không phải cú pháp policy của một nhà cung cấp. Triển khai bằng ngôn ngữ policy chính thức và kiểm thử thứ tự ưu tiên giữa explicit deny, allow, inheritance và condition.

## 7. Mạng và dịch vụ mặc định

Hệ thống mới không nên công khai mọi port hoặc cho phép mọi luồng mạng. Chỉ bật listener và protocol cần thiết.

Các thiết lập nên cân nhắc:

- Firewall inbound mặc định từ chối; mở port theo inventory và caller.
- Egress chỉ cho phép endpoint cần thiết khi kiến trúc hỗ trợ.
- Không bind giao diện quản trị vào địa chỉ public nếu không có yêu cầu.
- Database chỉ nhận kết nối từ service hoặc subnet được phê duyệt.
- Tắt dịch vụ demo, debug, discovery và legacy protocol không cần.
- Dùng TLS cho kết nối có dữ liệu nhạy cảm hoặc qua mạng không tin cậy.
- Không để endpoint health/debug lộ thông tin nội bộ.
- Giới hạn DNS, proxy và service discovery theo trust boundary.
- Không dùng network location thay cho authentication và authorization.

Một số nền tảng có security group mặc định cho phép outbound rộng. Cần xác minh và điều chỉnh theo baseline, đồng thời không làm gián đoạn DNS, time sync, certificate validation, telemetry hoặc dependency bắt buộc.

## 8. Cấu hình hệ điều hành và host

Machine image hoặc OS installer nên tạo host ở trạng thái tối thiểu và có thể quản lý tập trung.

Baseline thường gồm:

- Cài đặt tối thiểu các package và service cần thiết.
- Cập nhật security patch trước khi đưa vào môi trường thật.
- Tắt tài khoản, daemon và protocol không sử dụng.
- Dùng tài khoản service không đặc quyền.
- Bảo vệ SSH/RDP và giới hạn nguồn truy cập.
- Bật logging, audit và đồng bộ thời gian.
- Cấu hình firewall host.
- Áp dụng filesystem permission phù hợp.
- Bảo vệ boot, disk và secret theo khả năng nền tảng.
- Cấu hình endpoint protection và monitoring đã phê duyệt.
- Không để compiler, debug tool hoặc package manager dư thừa trong host chuyên dụng nếu không cần.

Ví dụ baseline SSH trên Linux có thể yêu cầu:

```text
PermitRootLogin no
PasswordAuthentication no
PubkeyAuthentication yes
AllowTcpForwarding no
X11Forwarding no
MaxAuthTries 4
LoginGraceTime 30
```

Các giá trị cần phù hợp với kiến trúc xác thực và khả năng recovery. Không tắt password authentication trước khi xác minh SSH key, bastion, break-glass và quy trình truy cập khẩn cấp hoạt động. Cú pháp và hiệu lực phải được kiểm tra bằng cấu hình thực tế của phiên bản OpenSSH.

## 9. Ứng dụng và API mặc định

Ứng dụng mới cần được cấu hình theo hướng không phơi lộ thông tin và từ chối hành động ngoài quyền.

Một số default:

- Debug mode và verbose error page tắt trong production.
- Stack trace, đường dẫn nội bộ và secret không xuất hiện trong response.
- Authentication bắt buộc với endpoint cần bảo vệ.
- Authorization được thực hiện ở server và theo từng object.
- CORS không cho phép mọi origin kèm credential nếu không có lý do.
- Session cookie dùng thuộc tính phù hợp như Secure, HttpOnly và SameSite.
- CSRF protection được bật cho luồng xác thực dựa trên cookie khi cần.
- Request body, upload, timeout và rate được giới hạn.
- Input validation và output encoding được áp dụng theo context.
- Security headers và Content-Type được cấu hình đúng.
- Endpoint admin, metrics và debug không public ngoài ý muốn.
- Response chỉ chứa trường cần thiết.

Cấu hình mặc định của framework có thể thay đổi theo phiên bản hoặc template. Cần kiểm tra runtime behavior, không chỉ dựa vào tên option hoặc tài liệu cũ.

## 10. Cloud và storage mặc định

Cloud resource thường được tạo từ API, console, IaC hoặc account vending. Thiết kế secure default tại các template và policy cấp tổ chức.

Đối với cloud account/project:

- Bật audit log và gửi tới nơi lưu độc lập.
- Bật MFA hoặc identity federation cho truy cập quản trị.
- Giới hạn quyền tạo principal, access key và thay đổi policy.
- Bật policy ngăn public exposure ngoài trường hợp được phê duyệt.
- Thiết lập tagging và owner bắt buộc.
- Cấu hình region và network theo yêu cầu tổ chức.
- Giới hạn service quota và cảnh báo tài nguyên bất thường.

Đối với storage:

- Private by default.
- Block public access theo baseline.
- Encryption at rest bật bằng key được quản lý phù hợp.
- TLS hoặc secure transport bắt buộc.
- Versioning và retention khi cần.
- Logging và access audit được cấu hình.
- Quyền đọc/ghi theo principal và prefix.
- Không để access key trong metadata hoặc image.

Ví dụ cấu hình khai báo mang tính minh họa:

```hcl
resource "aws_s3_bucket_public_access_block" "reports" {
  bucket                  = aws_s3_bucket.reports.id
  block_public_acls       = true
  ignore_public_acls      = true
  block_public_policy     = true
  restrict_public_buckets = true
}
```

Cấu hình cần được review cùng bucket policy, ACL, access point, organization policy và các đường truy cập khác. Block public access không thay thế việc kiểm tra quyền nội bộ hoặc quyền cross-account.

## 11. Container và Kubernetes mặc định

Container image và workload template cần mặc định giảm quyền và giảm thành phần.

- Dùng image từ registry tin cậy và pin digest trong môi trường cần tính tái lập.
- Chạy bằng non-root user khi có thể.
- Không dùng privileged mode.
- Tắt privilege escalation.
- Drop Linux capabilities không cần.
- Dùng read-only root filesystem nếu ứng dụng hỗ trợ.
- Dùng seccomp profile phù hợp.
- Không mount hostPath hoặc container runtime socket tùy tiện.
- Không tự động mount service account token nếu workload không cần Kubernetes API.
- Network policy hạn chế ingress/egress.
- Resource request/limit và probe được định nghĩa.
- Secret được cấp qua cơ chế quản lý bí mật, không đóng gói trong image.

Ví dụ Pod security context:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample-api
  namespace: apps
spec:
  automountServiceAccountToken: false
  containers:
    - name: api
      image: registry.example.com/team/api@sha256:REPLACE_WITH_DIGEST
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop:
            - ALL
        seccompProfile:
          type: RuntimeDefault
```

Đây là baseline minh họa. Thay digest bằng giá trị thật và bổ sung volume, port, resource limit, probe theo workload. Kiểm thử khả năng ghi file tạm, truy cập thư viện, signal handling và shutdown trước khi áp dụng rộng.

## 12. Database, message broker và middleware

Dịch vụ dữ liệu mới nên bắt đầu ở chế độ không công khai, có xác thực, quyền tối thiểu và mã hóa phù hợp.

Database:

- Không dùng tài khoản superuser làm tài khoản ứng dụng.
- Tắt anonymous access và tài khoản mẫu.
- Tạo role riêng theo workload.
- Chỉ mở port cho network được phép.
- Bật TLS khi kết nối qua mạng.
- Bật audit log phù hợp.
- Mã hóa storage và backup.
- Giới hạn connection, query timeout và resource.

Message broker/cache:

- Yêu cầu authentication và authorization.
- Không cho phép guest hoặc anonymous theo mặc định.
- Giới hạn topic, queue, namespace và action.
- Bật TLS khi cần.
- Không expose management interface công khai.
- Giới hạn retention, message size và consumer access.
- Bảo vệ credential và rotation.

Middleware như search engine, metrics, dashboard và admin console thường bị phơi lộ do cài đặt nhanh. Tắt endpoint demo và yêu cầu xác thực ngay từ lúc khởi tạo.

## 13. Secrets và khóa mặc định

Không tạo hoặc lưu secret dùng chung trong source, image, template hoặc tài liệu. Hệ thống mới cần có quy trình cấp phát secret riêng và giới hạn quyền đọc.

Secure default cho secrets:

- Không có credential mẫu có thể dùng ở production.
- Không log giá trị secret.
- Dùng secret manager hoặc cơ chế identity federation.
- Tạo secret với entropy phù hợp và duy nhất theo workload.
- Quy định expiration hoặc rotation theo loại credential.
- Hạn chế quyền đọc, ghi và quản trị secret.
- Bảo vệ backup và audit log của secret store.
- Không trả secret trong API response hoặc error message.
- Thu hồi credential khi service retire hoặc owner thay đổi.

Đối với encryption key, tách quyền sử dụng key khỏi quyền quản trị key. Key mới nên dùng thuật toán và kích thước được tổ chức phê duyệt, có owner, purpose, rotation và recovery policy. Không xóa key cũ nếu dữ liệu hoặc artifact vẫn cần giải mã/xác minh.

## 14. Logging, monitoring và error handling

Một hệ thống mới nên tạo audit trail đủ để điều tra và giám sát. Logging mặc định cần ghi sự kiện bảo mật quan trọng nhưng không ghi credential hoặc dữ liệu nhạy cảm không cần thiết.

Các sự kiện nên xem xét:

- Authentication thành công/thất bại.
- Thay đổi quyền, role và policy.
- Tạo, rotate, disable và revoke credential.
- Thay đổi network, firewall và public exposure.
- Tạo/xóa tài nguyên và thay đổi cấu hình.
- Truy cập dữ liệu nhạy cảm.
- Thao tác quản trị và break-glass.
- Thay đổi cấu hình security baseline.

Đồng bộ thời gian bằng nguồn tin cậy và ghi timezone. Gửi log tới nơi lưu độc lập, giới hạn quyền xóa và thiết lập retention. Bật alert cho hành vi có rủi ro cao.

Error handling nên trả thông báo an toàn, không để lộ stack trace, secret, SQL hoặc đường dẫn nội bộ. Thông tin chi tiết chỉ nên có trong log bảo vệ và liên kết với correlation ID.

## 15. Secure defaults trong môi trường development, test và production

Không nên dùng một cấu hình yếu ở development rồi hy vọng production tự được gia cố. Mỗi môi trường cần baseline rõ ràng và ranh giới credential/dữ liệu riêng.

| Hạng mục | Development | Test/Staging | Production |
|---|---|---|---|
| Debug | Có thể bật cục bộ, chỉ trên máy phát triển | Tắt hoặc giới hạn | Tắt |
| Dữ liệu | Dữ liệu giả lập hoặc đã giảm định danh | Dataset kiểm thử được phê duyệt | Dữ liệu theo phân quyền |
| Identity | Danh tính dev riêng | Danh tính staging riêng | Workload identity và quyền tối thiểu |
| Secret | Secret dev riêng | Secret staging riêng | Secret production trong vault |
| Network | Cô lập, không mở tùy tiện | Giống production ở điểm quan trọng | Allow-list và segmentation |
| Logging | Đủ phục vụ debug, không chứa secret | Audit và test telemetry | Audit, monitoring và retention |
| Access | Developer theo nhiệm vụ | Nhóm test có phạm vi | Role theo nhiệm vụ, MFA quản trị |
| Release | Không tự động dùng artifact chưa kiểm tra | Kiểm thử artifact đã build | Artifact đã qua policy và phê duyệt |

Development không có nghĩa là không cần bảo mật. Máy phát triển có thể có source code, token và quyền truy cập production. Cần tách credential, bảo vệ endpoint và hạn chế đường kết nối.

## 16. Quản lý default bằng IaC và configuration as code

Cấu hình an toàn nên được định nghĩa trong mã nguồn có review, kiểm thử và versioning.

Thực hành:

- Dùng module/template chuẩn đã được phê duyệt.
- Có default an toàn trong module, không phụ thuộc người gọi nhớ truyền option.
- Dùng policy-as-code để kiểm tra public exposure, encryption, IAM và network.
- Tách biến môi trường khỏi secret.
- Pin phiên bản module/provider và artifact cần thiết.
- Review diff trước khi apply.
- Lưu state và audit theo chính sách.
- Kiểm tra drift định kỳ.
- Có quy trình cập nhật baseline và migration.
- Tạo tài nguyên mới qua pipeline có identity và quyền tối thiểu.

Không để biến cấu hình quan trọng có giá trị mặc định rỗng hoặc permissive nếu thiếu biến đó có thể mở truy cập. Với tham số bảo mật, nên fail validation khi người triển khai không cung cấp giá trị bắt buộc.

Ví dụ validation trong Terraform:

```hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "test", "staging", "prod"], var.environment)
    error_message = "environment must be an approved value."
  }
}
```

Ví dụ này kiểm soát giá trị môi trường hợp lệ, không phải toàn bộ security baseline. Các rule khác cần kiểm tra encryption, public access, IAM, logging và network.

## 17. Kiểm thử secure default

Kiểm thử phải xác nhận trạng thái thực tế khi cài mới hoặc tạo tài nguyên bằng đường chuẩn.

Các loại test:

- **Fresh install test:** Cài mới và xác minh tài khoản, service, port, debug và quyền mặc định.
- **Provisioning test:** Tạo resource bằng IaC/module và kiểm tra policy.
- **Negative access test:** Request không xác thực hoặc principal không được cấp quyền phải bị từ chối.
- **Configuration test:** Scanner hoặc policy-as-code phát hiện setting lệch baseline.
- **Upgrade test:** Nâng phiên bản không được vô tình bật lại default yếu hoặc reset policy.
- **Recovery test:** Restore backup hoặc DR không đưa credential và cấu hình cũ trở lại.
- **Drift test:** Thay đổi thủ công bị phát hiện và xử lý theo policy.
- **Regression test:** Mỗi thay đổi template không làm suy giảm baseline đã có.

Ma trận kiểm thử ví dụ:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Tạo bucket mới | Private, public access bị chặn |
| Tạo user mới | Không có quyền admin mặc định |
| Cài ứng dụng production profile | Debug off, error response không lộ chi tiết |
| Tạo Pod mới | Non-root, không privileged, token không tự mount nếu không cần |
| Tạo database | Không anonymous, role riêng và network giới hạn |
| Request không có identity | Bị từ chối ở endpoint cần xác thực |
| Tạo resource thiếu biến bảo mật bắt buộc | Pipeline fail rõ ràng |
| Nâng cấp hệ thống | Baseline được giữ nguyên hoặc migration được review |
| Thay đổi security group thủ công | Drift được phát hiện và cảnh báo |

Dùng môi trường thử nghiệm và fixture an toàn. Negative test cần kiểm tra cả response, audit log và trạng thái tài nguyên. Một trang UI không hiển thị tính năng không chứng minh backend đã từ chối truy cập.

## 18. Configuration drift và quản lý ngoại lệ

Cấu hình thực tế có thể lệch baseline do thay đổi thủ công, hotfix, thay đổi nhà cung cấp hoặc lỗi pipeline. Drift cần được phát hiện, phân loại và xử lý.

Quy trình:

1. Thu thập trạng thái thực tế từ API, agent hoặc scanner.
2. So sánh với desired state và baseline có version.
3. Xác định thay đổi, actor, thời điểm và tài nguyên.
4. Phân loại drift: hợp lệ, lỗi vận hành hay vi phạm bảo mật.
5. Khôi phục cấu hình an toàn hoặc tạo exception có phê duyệt.
6. Kiểm tra tác động và xác minh sau thay đổi.
7. Cập nhật IaC để tránh drift tái diễn.

Ngoại lệ cần có owner, lý do, phạm vi, rủi ro, biện pháp bù trừ, ngày hết hạn và người phê duyệt. Không để ngoại lệ trở thành cấu hình mặc định cho mọi tài nguyên mới. Khi hết hạn, tự động nhắc review hoặc khôi phục baseline theo kế hoạch.

Với emergency change, ghi lại người thực hiện, lý do, thời điểm, thay đổi và review sau sự cố. Không xóa lịch sử để làm trạng thái cấu hình trông như chưa từng thay đổi.

## 19. Cập nhật default và quản lý thay đổi

Nhà cung cấp có thể thay đổi default giữa các phiên bản. Một bản nâng cấp có thể thay đổi port, quyền, TLS policy, cipher suite, user mặc định hoặc hành vi logging.

Trước khi nâng cấp:

- Đọc release note và security advisory.
- So sánh default cũ/mới.
- Kiểm tra ảnh hưởng tới compatibility và availability.
- Cập nhật baseline và IaC.
- Kiểm thử fresh install, upgrade và rollback.
- Xác minh các cấu hình bảo mật không bị reset.
- Thông báo owner và cập nhật tài liệu vận hành.

Không giả định nâng cấp luôn tăng bảo mật. Cần xác minh các thay đổi có thể vô hiệu hóa kiểm soát hoặc thêm endpoint mới. Với module và image bên thứ ba, pin phiên bản và quản lý lịch cập nhật.

## 20. Tình huống minh họa: tạo dịch vụ API mới

Một nhóm triển khai API mới trên cloud và Kubernetes. Template ban đầu mở ingress rộng, chạy container bằng root, bật debug và dùng một secret chung với staging.

**Đánh giá**

- Public ingress không cần thiết cho toàn bộ endpoint.
- Container root làm tăng tác động nếu ứng dụng bị khai thác.
- Debug response có thể lộ stack trace và biến môi trường.
- Secret dùng chung phá vỡ ranh giới môi trường.
- Không có policy test ngăn cấu hình yếu được phát hành.

**Thiết kế secure default**

- Ingress chỉ mở endpoint nghiệp vụ cần thiết qua gateway.
- Authentication và authorization bật theo default.
- Container chạy non-root, drop capabilities và root filesystem chỉ đọc khi tương thích.
- Debug mode tắt; error response dùng mã ổn định.
- Workload identity và secret riêng cho production.
- Egress và database access theo allow-list.
- Audit log và monitoring gửi tới hệ thống độc lập.
- CI chạy policy-as-code và scan image/manifest trước release.

**Kiểm chứng**

Tạo một deployment mới từ template. Thử request không xác thực, truy cập endpoint quản trị, đọc secret ngoài scope và kiểm tra security context của Pod. Pipeline phải từ chối cấu hình privileged hoặc ingress không được phê duyệt. Sau rollout, đối chiếu cấu hình thực tế với desired state và lưu bằng chứng.

Khi template mới được dùng bởi nhiều nhóm, mỗi nhóm nhận cùng baseline an toàn. Nếu một service cần mở quyền đặc biệt, thay đổi được khai báo rõ và review riêng thay vì sửa default cho toàn bộ module.

## 21. Lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Giữ tài khoản và mật khẩu mặc định | Credential dễ đoán hoặc dùng chung | Tạo credential riêng, buộc bootstrap an toàn |
| Mặc định allow mọi truy cập | Endpoint hoặc tài nguyên bị phơi lộ | Deny by default và allow-list |
| Debug bật trong production | Lộ stack trace, config hoặc dữ liệu | Debug off trong production profile |
| Tài nguyên cloud public mặc định | Dữ liệu có thể bị truy cập ngoài ý muốn | Private by default, policy guardrail |
| Container chạy privileged/root | Tăng khả năng leo thang và ảnh hưởng host | Non-root, drop capabilities, read-only FS |
| Dùng secret chung nhiều môi trường | Một lần lộ có thể ảnh hưởng nhiều môi trường | Secret riêng theo workload và environment |
| Cấu hình chỉ sửa thủ công | Resource mới quay lại cấu hình yếu | IaC/module chuẩn và policy-as-code |
| Không test fresh install | Không phát hiện default yếu ban đầu | Test cài mới và provisioning |
| Nâng cấp reset cấu hình | Kiểm soát bị suy giảm sau upgrade | Upgrade test và configuration diff |
| Ngoại lệ không hết hạn | Drift trở thành trạng thái lâu dài | Owner, deadline và review tự động |
| Chỉ ẩn nút trên UI | Backend vẫn có thể cho phép request | Authorization phía server |
| Không theo dõi drift | Thay đổi thủ công không được phát hiện | Continuous compliance và audit |

## 22. Chỉ số theo dõi

Các chỉ số giúp đánh giá mức độ áp dụng secure default:

- Tỷ lệ tài nguyên mới tuân thủ baseline ngay lần tạo đầu tiên.
- Tỷ lệ module/IaC template có security test.
- Số tài nguyên public ngoài policy.
- Số tài khoản hoặc credential mặc định còn tồn tại.
- Tỷ lệ workload chạy non-root và không privileged khi phù hợp.
- Tỷ lệ service production tắt debug.
- Tỷ lệ tài nguyên bật logging, encryption và owner tag.
- Số drift chưa xử lý và tuổi drift.
- Số exception quá hạn.
- Tỷ lệ fresh install/upgrade test đạt.
- Thời gian từ phát hiện default yếu đến khi baseline/template được sửa.

Không chỉ đo tỷ lệ tuân thủ cuối kỳ. Cần đo trạng thái ngay khi provisioning và khả năng duy trì sau upgrade, recovery và thay đổi vận hành.

## 23. Checklist triển khai

### Thiết kế default

- [ ] Xác định mục đích, dữ liệu, trust boundary và môi trường.
- [ ] Deny by default cho truy cập và network.
- [ ] Không có mật khẩu hoặc credential dùng chung mặc định.
- [ ] Tài nguyên private/restricted cho tới khi được phê duyệt mở.
- [ ] Tắt debug, demo, guest và service không cần.
- [ ] Cấp quyền tối thiểu cho user và workload.

### Hardening các lớp

- [ ] OS/host có package và service tối thiểu.
- [ ] API bật authentication, authorization và validation.
- [ ] Cloud bật audit, encryption và public access guardrail.
- [ ] Container chạy non-root, không privileged và hạn chế capability.
- [ ] Database/middleware yêu cầu auth và network allow-list.
- [ ] Secrets riêng theo workload, được bảo vệ và có vòng đời.
- [ ] Logging và monitoring đủ để điều tra.

### Kiểm chứng và duy trì

- [ ] Có test fresh install, provisioning và negative access.
- [ ] Có test upgrade, recovery và regression.
- [ ] Baseline được quản lý bằng code và version.
- [ ] Có policy-as-code và drift detection.
- [ ] Ngoại lệ có owner, lý do, thời hạn và biện pháp bù trừ.
- [ ] Có review khi nhà cung cấp thay đổi default.
- [ ] Có bằng chứng test và trạng thái thực tế của tài nguyên.

## 24. Bài tập thực hành

**Bài tập 1: Đánh giá cấu hình mặc định**

Chọn một ứng dụng hoặc dịch vụ trong môi trường học tập. Tạo mới theo hướng dẫn mặc định và ghi nhận tài khoản, port, endpoint, debug, quyền, TLS, logging và storage. Đánh dấu các giá trị cần thay đổi trước production.

**Bài tập 2: Thiết kế baseline**

Viết baseline cho một API chạy trên Kubernetes, gồm identity, network, container security context, secrets, logging và error handling. Phân biệt default áp dụng cho mọi workload và exception riêng.

**Bài tập 3: Viết policy test**

Tạo ít nhất năm kiểm tra tự động cho tài nguyên mới: bucket private, IAM không wildcard, Pod non-root, debug off và database không public. Mô phỏng một cấu hình vi phạm để xác nhận pipeline chặn.

**Bài tập 4: Phát hiện configuration drift**

Tạo một thay đổi thủ công trong môi trường thử nghiệm, ví dụ mở thêm ingress rule. Thu thập trạng thái thực tế, so sánh với desired state, xác định actor và khôi phục baseline.

**Bài tập 5: Kiểm thử upgrade**

Nâng một ứng dụng hoặc module cấu hình trong môi trường test. So sánh default trước/sau, xác minh policy không bị reset và ghi lại bằng chứng regression test.

**Tiêu chí hoàn thành**

Người học hoàn thành khi thiết kế được baseline an toàn cho một thành phần, thể hiện được deny-by-default và least privilege, triển khai default bằng code, kiểm thử cài mới/nâng cấp, phát hiện drift và quản lý ngoại lệ có thời hạn.

## Thuật ngữ

- **Secure default:** Giá trị mặc định an toàn khi hệ thống được cài đặt hoặc tạo mới.
- **Deny by default:** Từ chối nếu chưa có quyền cho phép rõ ràng.
- **Fail-safe:** Khi không thể xác minh điều kiện an toàn, hệ thống chọn hành vi bảo vệ.
- **Security baseline:** Bộ yêu cầu cấu hình tối thiểu được tổ chức phê duyệt.
- **Hardening:** Giảm bề mặt tấn công bằng cấu hình và thành phần an toàn.
- **Configuration drift:** Sai lệch giữa cấu hình thực tế và desired state/baseline.
- **Policy-as-code:** Biểu diễn và kiểm tra chính sách bằng mã có thể version và tự động hóa.
- **Exception:** Sai lệch được phê duyệt có phạm vi, owner và thời hạn.
- **Bootstrap:** Giai đoạn khởi tạo ban đầu của hệ thống hoặc danh tính.
- **Least privilege:** Chỉ cấp quyền cần thiết cho nhiệm vụ.
- **Guardrail:** Kiểm soát ngăn tài nguyên vượt khỏi giới hạn bảo mật đã đặt.

Secure default giúp hệ thống bắt đầu từ trạng thái ít quyền, ít dịch vụ và ít đường truy cập hơn. Khi baseline được định nghĩa trong template, kiểm thử tại thời điểm provisioning và giám sát drift trong vận hành, tổ chức giảm phụ thuộc vào thao tác thủ công và giữ được cấu hình an toàn xuyên suốt vòng đời tài sản.

