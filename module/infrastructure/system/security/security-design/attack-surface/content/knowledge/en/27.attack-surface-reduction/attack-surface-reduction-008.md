# Tối thiểu hóa đặc quyền dịch vụ

> Chương: Attack surface reduction  
> Đề bài: Minimize service privilege

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích vì sao quyền quá rộng của một service làm tăng bề mặt tấn công và mức độ ảnh hưởng khi service bị xâm phạm.
- Lập bản kiểm kê danh tính dịch vụ, tài nguyên, hành động và quyền hiệu lực trên các lớp ứng dụng, cloud, hệ điều hành, container, cơ sở dữ liệu và mạng.
- Thiết kế quyền theo nguyên tắc đặc quyền tối thiểu, giới hạn theo tài nguyên, hành động, điều kiện và thời gian.
- Tách danh tính theo workload, môi trường và nhiệm vụ; loại bỏ credential dùng chung và quyền quản trị thường trực.
- Kiểm chứng quyền thực tế, phát hiện quyền thừa và triển khai thay đổi có kiểm soát.

## 1. Vì sao phải tối thiểu hóa đặc quyền dịch vụ?

Một dịch vụ thường cần truy cập dữ liệu, gọi API, ghi log, đọc cấu hình, sử dụng khóa mã hóa hoặc tương tác với một dịch vụ khác. Mỗi quyền đó tạo ra một khả năng hành động. Nếu danh tính của dịch vụ bị đánh cắp, tiến trình bị khai thác hoặc cấu hình bị thay đổi, kẻ tấn công có thể sử dụng chính những quyền hợp lệ này để mở rộng phạm vi xâm nhập.

Ví dụ, một dịch vụ chỉ tạo báo cáo cuối ngày nhưng chạy bằng tài khoản quản trị cơ sở dữ liệu. Khi lỗi chèn lệnh SQL xảy ra, kẻ tấn công có thể đọc dữ liệu ngoài phạm vi báo cáo, sửa bản ghi hoặc tạo tài khoản mới. Lỗ hổng ban đầu nằm ở ứng dụng; quyền quá rộng biến nó thành sự cố dữ liệu và toàn vẹn hệ thống.

Nguyên tắc đặc quyền tối thiểu yêu cầu mỗi danh tính dịch vụ chỉ có những quyền cần thiết để hoàn thành nhiệm vụ đã xác định, trên đúng tài nguyên, trong đúng ngữ cảnh và khoảng thời gian cần thiết. Quyền phải được cấp có chủ đích, có chủ sở hữu, có căn cứ nghiệp vụ và có thể kiểm chứng.

Tối thiểu hóa đặc quyền làm giảm khả năng khai thác sau khi xâm nhập. Nó cũng giới hạn di chuyển ngang, truy cập dữ liệu ngoài phạm vi, thay đổi cấu hình và tác động dây chuyền giữa các thành phần. Đây là một biện pháp giảm bề mặt tấn công vì nó thu hẹp tập hợp hành động mà một điểm xâm nhập có thể thực hiện.

## 2. Đặc quyền dịch vụ gồm những lớp nào?

Không nên chỉ xem xét quyền IAM trên cloud. Một service có thể nhận quyền từ nhiều lớp cùng lúc; quyền hiệu lực là tổng hợp của danh tính, chính sách, nhóm, vai trò, quyền mặc định, cấu hình runtime và đường truy cập mạng.

| Lớp | Ví dụ quyền cần xem xét | Rủi ro khi quyền quá rộng |
|---|---|---|
| Danh tính workload | Service account, managed identity, workload identity, client credential | Mạo danh service hoặc dùng credential ở workload khác |
| Cloud IAM | Đọc/ghi object, quản lý khóa, tạo máy ảo, sửa policy | Truy cập dữ liệu hoặc chiếm quyền quản trị cloud |
| Hệ điều hành | UID/GID, sudo, Linux capabilities, quyền file và socket | Đọc bí mật, sửa hệ thống hoặc leo thang đặc quyền |
| Container/orchestrator | Privileged container, host namespace, Kubernetes RBAC | Thoát ranh giới container hoặc kiểm soát cluster |
| Cơ sở dữ liệu | SELECT, INSERT, UPDATE, DELETE, DDL, quyền quản trị | Đọc, sửa, xóa dữ liệu ngoài nhiệm vụ |
| Mạng | Kết nối inbound/outbound, quyền gọi dịch vụ nội bộ | Truy cập các dịch vụ không liên quan, di chuyển ngang |
| Bí mật và khóa | Đọc secret, giải mã, ký, phát hành token | Lấy credential hoặc sử dụng khóa cho mục đích khác |
| Pipeline và triển khai | Build, deploy, thay đổi hạ tầng, phát hành artifact | Biến pipeline thành đường chiếm quyền môi trường chạy |

Cần phân biệt ba khái niệm:

- **Xác thực** xác định danh tính đang gọi.
- **Ủy quyền** quyết định danh tính đó được phép làm gì với tài nguyên nào.
- **Đặc quyền hiệu lực** là tập quyền thực sự có thể sử dụng sau khi hệ thống kết hợp các policy, group, role, binding, điều kiện và cấu hình runtime.

Một policy trông có vẻ hẹp vẫn có thể tạo ra quyền rộng nếu danh tính đồng thời thuộc nhóm khác, kế thừa role khác hoặc chạy trong môi trường có quyền mặc định cao. Vì vậy, kiểm tra văn bản policy là cần thiết nhưng chưa đủ.

## 3. Kiểm kê danh tính và quyền hiện tại

Bắt đầu bằng danh sách service đang hoạt động và danh tính mà mỗi service sử dụng. Không suy đoán từ tên tài khoản; hãy xác minh qua cấu hình triển khai, runtime, hệ thống IAM, log xác thực và chủ sở hữu dịch vụ.

Với từng service, thu thập tối thiểu:

| Trường | Câu hỏi cần trả lời |
|---|---|
| Service và owner | Thành phần nào sử dụng danh tính? Ai chịu trách nhiệm nghiệp vụ và kỹ thuật? |
| Môi trường | Danh tính thuộc dev, test, staging hay production? |
| Principal | Service account, role, managed identity hay credential nào được sử dụng? |
| Nhiệm vụ | Những thao tác nghiệp vụ nào thực sự cần thiết? |
| Tài nguyên | Service cần truy cập bucket, bảng, queue, API, secret hay máy chủ nào? |
| Hành động | Cần đọc, ghi, cập nhật, xóa, liệt kê, gọi hay quản trị? |
| Điều kiện | Có thể giới hạn theo namespace, tenant, prefix, network, source identity hoặc thời gian không? |
| Bằng chứng sử dụng | Log nào cho thấy quyền đã được dùng, vào thời điểm nào và bởi workload nào? |
| Phụ thuộc | Thành phần nào gọi service và service gọi tiếp thành phần nào? |
| Vòng đời | Ai phê duyệt, khi nào rà soát, và cách thu hồi quyền là gì? |

Nguồn bằng chứng thường gồm cấu hình khai báo, policy IAM, role binding, manifest triển khai, file unit của systemd, grant trong cơ sở dữ liệu, secret manager, audit log và telemetry ở runtime. Ghi lại cả quyền được khai báo lẫn quyền quan sát được sử dụng.

Log không chứng minh rằng một quyền chưa từng dùng là không cần thiết. Một tác vụ theo tháng hoặc xử lý khẩn cấp có thể ít xuất hiện. Hãy đối chiếu log với lịch nghiệp vụ, runbook, chủ sở hữu và các luồng xử lý lỗi trước khi thu hồi.

Không thu thập secret dạng rõ để lập kiểm kê. Chỉ ghi định danh secret, phạm vi, principal được phép đọc, mục đích và thông tin vòng đời.

## 4. Quy trình xác định quyền tối thiểu

### Bước 1: Mô tả nhiệm vụ bằng hành động cụ thể

Tránh mô tả chung như “service cần quyền truy cập storage”. Viết rõ service cần đọc object nào, ghi vào prefix nào, có cần liệt kê không, có cần xóa không và thao tác diễn ra trong luồng nào.

Ví dụ:

- Dịch vụ tạo báo cáo đọc dữ liệu tổng hợp từ bảng `daily_metrics`.
- Dịch vụ ghi file kết quả vào prefix `exports/daily/`.
- Dịch vụ gửi thông báo lên một queue cụ thể.
- Dịch vụ không cần tạo bucket, sửa policy, xóa dữ liệu nguồn hoặc đọc secret của workload khác.

Danh sách hành động là cơ sở để chuyển yêu cầu nghiệp vụ thành policy có thể kiểm tra.

### Bước 2: Chọn danh tính riêng cho workload

Mỗi service hoặc nhóm workload có cùng ranh giới tin cậy nên có danh tính riêng. Tách danh tính giữa production và non-production, giữa các tenant có yêu cầu cô lập, và giữa các nhiệm vụ có mức rủi ro khác nhau.

Không dùng một tài khoản dịch vụ chung cho nhiều ứng dụng chỉ vì dễ cấu hình. Khi một workload bị xâm phạm, credential dùng chung khiến việc xác định nguồn truy cập và thu hồi quyền trở nên khó khăn; đồng thời mở rộng phạm vi tác động sang các workload còn lại.

### Bước 3: Thu hẹp tài nguyên

Ưu tiên gắn quyền với ARN, resource ID, tên bảng, queue, namespace, schema hoặc đường dẫn cụ thể. Nếu hệ thống hỗ trợ điều kiện theo tag, tenant, prefix hoặc project, dùng điều kiện đó để ràng buộc thêm.

Quyền trên toàn bộ tài khoản, toàn bộ project, mọi bucket hoặc mọi namespace chỉ nên tồn tại khi có lý do kỹ thuật được ghi nhận và có biện pháp bù trừ phù hợp.

### Bước 4: Thu hẹp hành động

Cấp đúng thao tác mà service cần. Ví dụ, service đọc báo cáo thường cần `GetObject`, không cần `PutObject`, `DeleteObject` hay quyền quản trị bucket. Service gửi thông điệp có thể cần gửi vào một queue, không cần đọc hoặc xóa mọi queue.

Tránh wildcard hành động như `*` hoặc nhóm quyền quản trị tổng quát. Nếu một thao tác quản trị thực sự cần thiết, tách nó thành workflow riêng, có phê duyệt và thời hạn.

### Bước 5: Ràng buộc theo ngữ cảnh và thời gian

Dùng các điều kiện có ý nghĩa với kiến trúc: chỉ từ workload identity đã xác thực, chỉ trong một namespace, chỉ từ endpoint riêng, chỉ cho một tenant, chỉ qua dịch vụ được chỉ định hoặc chỉ trong khoảng thời gian cấp quyền.

Quyền thường trực nên được thay bằng token ngắn hạn, role được assume có thời hạn hoặc cơ chế phê duyệt theo phiên khi nền tảng hỗ trợ.

### Bước 6: Kiểm tra quyền hiệu lực và trường hợp bị từ chối

Mô phỏng hoặc kiểm tra policy sau khi tổng hợp quyền. Xác nhận thao tác hợp lệ vẫn thành công và thao tác ngoài phạm vi bị từ chối. Kiểm tra cả đường gọi trực tiếp lẫn đường gọi qua service trung gian.

### Bước 7: Triển khai, quan sát và rà soát

Triển khai thay đổi theo từng service hoặc nhóm nhỏ. Theo dõi lỗi authorization, độ trễ, hàng đợi, tác vụ định kỳ và log audit. Khi hệ thống ổn định, loại bỏ policy cũ và ghi nhận chủ sở hữu, lý do, ngày rà soát tiếp theo.

## 5. Tách danh tính theo nhiệm vụ và môi trường

Một service có thể có nhiều chức năng với yêu cầu quyền khác nhau. Không nên gom tất cả vào một principal nếu có thể tách thành các workload hoặc role riêng.

Ví dụ với hệ thống báo cáo:

| Thành phần | Quyền phù hợp | Quyền không nên có |
|---|---|---|
| Worker đọc dữ liệu | Đọc các bảng tổng hợp được chỉ định | DDL, quản trị DB, đọc bảng bí mật |
| Worker xuất file | Ghi vào prefix xuất báo cáo | Xóa object nguồn, sửa bucket policy |
| Worker gửi thông báo | Gửi vào một queue cụ thể | Liệt kê hoặc xóa queue khác |
| Job triển khai | Triển khai phiên bản ứng dụng theo pipeline | Đọc dữ liệu nghiệp vụ production |
| Job quản trị schema | Thực hiện migration theo đợt phát hành | Được dùng làm identity runtime thường trực |

Tách nhiệm vụ giúp giảm quyền của từng thành phần và tạo ranh giới rõ ràng khi điều tra sự cố. Nếu cần một workflow kết hợp nhiều bước, mỗi bước nên dùng principal riêng hoặc token giới hạn theo tác vụ.

Môi trường dev không nên dùng lại credential production. Dữ liệu thử nghiệm cũng không nên tự động kế thừa quyền truy cập dữ liệu thật. Dùng danh tính và tài nguyên riêng giúp một lỗi ở môi trường thử nghiệm không trở thành đường vào production.

## 6. Thu hẹp quyền Cloud IAM

Cloud IAM cần giới hạn đồng thời principal, action, resource và condition. Ví dụ dưới đây minh họa một role chỉ được đọc object trong prefix xuất báo cáo và liệt kê đúng prefix đó trên một bucket. Tên tài khoản, bucket và vùng là giá trị mẫu cần thay bằng định danh thực tế.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadDailyExports",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject"
      ],
      "Resource": "arn:aws:s3:::reports-prod/exports/daily/*"
    },
    {
      "Sid": "ListDailyExports",
      "Effect": "Allow",
      "Action": [
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::reports-prod",
      "Condition": {
        "StringLike": {
          "s3:prefix": [
            "exports/daily/*"
          ]
        }
      }
    }
  ]
}
```

Khi áp dụng policy tương tự, cần xác minh cú pháp và ngữ nghĩa theo nhà cung cấp cloud, đặc biệt với điều kiện, resource-level permission và quyền được kế thừa. Một số thao tác không hỗ trợ giới hạn tài nguyên ở cùng mức chi tiết; khi đó cần tách role, dùng proxy có kiểm soát hoặc giảm phạm vi của dịch vụ chứa thao tác đó.

Các nguyên tắc thực hành:

- Ưu tiên workload identity hoặc managed identity thay cho access key dài hạn.
- Không cấp quyền quản trị IAM, tạo credential hoặc sửa trust policy cho service runtime nếu nhiệm vụ không yêu cầu.
- Tách quyền đọc dữ liệu, ghi dữ liệu, mã hóa/giải mã và quản trị khóa.
- Giới hạn quyền theo resource cụ thể và điều kiện phù hợp.
- Rà soát quyền kế thừa từ group, permission set, organization policy và role assumption.
- Dùng audit log và công cụ phân tích quyền để tìm policy không dùng hoặc quyền có khả năng gây tác động lớn; xác minh nghiệp vụ trước khi xóa.

Không coi một policy có ít dòng là policy an toàn. Một câu lệnh cho phép `*` có thể rộng hơn nhiều so với một policy dài có điều kiện rõ ràng.

## 7. Giới hạn quyền tiến trình trên hệ điều hành

Service không nên chạy bằng `root` hoặc tài khoản quản trị nếu không cần. Tạo UID/GID riêng, chỉ cấp quyền đọc/ghi vào thư mục dữ liệu của service và giới hạn khả năng gọi lệnh đặc quyền.

Ví dụ cấu hình systemd minh họa:

```ini
[Service]
User=svc-report
Group=svc-report
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ProtectHome=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictSUIDSGID=yes
CapabilityBoundingSet=
ReadWritePaths=/var/lib/report
```

Cấu hình này cần được kiểm thử với đường dẫn, thư viện và nhu cầu ghi thực tế của ứng dụng. `ProtectSystem=strict` làm hệ thống file ở chế độ chỉ đọc theo phạm vi systemd; `ReadWritePaths` mở quyền ghi cho thư mục được chỉ định. `CapabilityBoundingSet=` loại bỏ Linux capabilities khỏi tiến trình, vì vậy phải xác minh service không cần capability đặc biệt.

Ngoài ra:

- Không đặt service vào nhóm có quyền đọc file cấu hình hoặc secret của workload khác.
- Không cấp sudo không giới hạn; nếu cần lệnh quản trị, giới hạn chính xác binary, tham số và chủ sở hữu.
- Bảo vệ file socket, PID, log và thư mục tạm theo đúng owner/group.
- Tránh để file cấu hình có chứa credential ở chế độ đọc được bởi mọi người dùng.
- Theo dõi tiến trình con: một service chạy bằng UID ít quyền vẫn có thể gọi chương trình khác với quyền tương đương.

## 8. Giới hạn quyền container và Kubernetes

Container không tự động tạo ra ranh giới bảo mật hoàn chỉnh. Quyền của container phụ thuộc user trong container, Linux capabilities, namespace, volume mount, runtime và cấu hình của node.

Ví dụ cấu hình rút gọn:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-worker
  namespace: reporting
automountServiceAccountToken: false
---
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
  namespace: reporting
spec:
  serviceAccountName: report-worker
  containers:
    - name: worker
      image: example.invalid/report-worker:1.0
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

Đây là ví dụ minh họa; cần thay image, cấu hình volume và tham số theo workload. Nếu ứng dụng cần ghi file tạm, mount một volume riêng với quyền sở hữu phù hợp thay vì mở quyền ghi toàn bộ root filesystem.

Với Kubernetes RBAC:

- Tạo ServiceAccount riêng trong namespace phù hợp.
- Chỉ bật tự động mount token khi workload cần gọi Kubernetes API.
- Nếu cần API, tạo Role với verb và resource tối thiểu; tránh ClusterRoleBinding rộng.
- Dùng `resourceNames` khi phù hợp để giới hạn đối tượng cụ thể.
- Không cấp `create`, `delete`, `patch` hoặc `update` cho secrets, pods, roles và service accounts nếu nhiệm vụ không yêu cầu.
- Tránh `privileged: true`, `hostNetwork`, `hostPID`, `hostPath` và quyền thêm capability nếu chưa có phân tích rủi ro.
- Kiểm tra cả quyền của node, admission policy và workload identity kết nối cloud.

Ví dụ Role chỉ cho phép đọc một ConfigMap đã xác định:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reporting
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-config"]
    verbs: ["get"]
```

Không gán quyền đọc toàn bộ secrets chỉ để lấy một cấu hình. ConfigMap và Secret có mục đích khác nhau; credential phải được cấp qua secret manager hoặc cơ chế phù hợp, với quyền đọc giới hạn theo workload.

## 9. Giới hạn quyền cơ sở dữ liệu

Tạo database role riêng cho từng service và cấp quyền trên schema, bảng hoặc view cần thiết. Tránh dùng tài khoản owner, superuser hoặc tài khoản migration làm tài khoản runtime.

Ví dụ service báo cáo chỉ đọc một view:

```sql
CREATE ROLE report_reader LOGIN;
GRANT CONNECT ON DATABASE analytics TO report_reader;
GRANT USAGE ON SCHEMA reporting TO report_reader;
GRANT SELECT ON TABLE reporting.daily_summary TO report_reader;
```

Ví dụ này cần được điều chỉnh theo hệ quản trị cơ sở dữ liệu, cơ chế đăng nhập và quyền mặc định của schema. Với PostgreSQL, cần kiểm tra cả quyền trên sequence, function, schema, default privileges và các role mà principal được kế thừa.

Một số nguyên tắc:

- Dùng view đã giới hạn cột hoặc hàng khi service không cần toàn bộ bảng.
- Tách role đọc, ghi và migration.
- Chỉ cấp `INSERT`, `UPDATE` hoặc `DELETE` trên bảng cụ thể nếu luồng nghiệp vụ cần.
- Không cấp quyền tạo extension, role, database hoặc sửa schema cho tài khoản runtime thông thường.
- Dùng transaction và giới hạn thời gian truy vấn để giảm tác động của lỗi.
- Rà soát quyền PUBLIC, role membership, stored procedure và quyền thực thi function.
- Ghi log truy cập nhạy cảm theo yêu cầu bảo vệ dữ liệu và chính sách lưu trữ.

Khi service cần ghi một số cột, cân nhắc API hoặc stored procedure được thiết kế có chủ đích thay vì cấp quyền sửa toàn bộ bảng.

## 10. Giới hạn đường truy cập mạng

Quyền IAM không thay thế kiểm soát mạng. Nếu service chỉ cần gọi database và một API nội bộ, giới hạn outbound tới đúng đích và cổng cần thiết. Tương tự, inbound chỉ nên mở cho caller đã xác định.

Kết hợp các lớp:

- Network policy hoặc firewall giới hạn nguồn, đích, giao thức và cổng.
- Service mesh hoặc API gateway xác thực workload và áp dụng authorization ở cấp dịch vụ.
- DNS và service discovery chỉ công bố endpoint cần thiết.
- Không cho phép mọi workload trong một subnet gọi mọi cổng nội bộ nếu không có yêu cầu.
- Ghi nhận luồng mạng thực tế để phát hiện phụ thuộc chưa được khai báo.

Allow-list mạng không chứng minh caller có quyền nghiệp vụ. Một workload nằm trong mạng tin cậy vẫn cần xác thực và ủy quyền ở tầng ứng dụng.

## 11. Quản lý secret, token và khóa

Credential là phương tiện sử dụng đặc quyền. Nếu một secret có quyền rộng, bất kỳ nơi nào đọc được secret đều có thể kế thừa quyền đó.

Thiết kế tốt cần:

- Cấp secret riêng cho từng service và môi trường.
- Lưu trong secret manager hoặc hệ thống quản lý danh tính phù hợp; tránh hard-code trong source, image, log và file cấu hình công khai.
- Cấp quyền đọc secret theo principal cụ thể.
- Dùng token ngắn hạn và audience/scope giới hạn khi nền tảng hỗ trợ.
- Xoay vòng credential theo mức độ nhạy cảm và khả năng vận hành.
- Thu hồi ngay credential khi service ngừng hoạt động, nghi bị lộ hoặc thay đổi owner.
- Tách quyền sử dụng khóa khỏi quyền quản trị vòng đời khóa.
- Không cho service đọc toàn bộ secret store chỉ vì cần một secret.

Khi xoay vòng, cần hỗ trợ giai đoạn chuyển tiếp có kiểm soát: phát hành credential mới, cập nhật workload, xác minh hoạt động, sau đó thu hồi credential cũ. Tránh để hai credential cùng tồn tại vô thời hạn.

## 12. Giới hạn quyền của CI/CD và công cụ vận hành

Pipeline có thể triển khai mã, đọc artifact, truy cập registry và thay đổi hạ tầng. Nếu pipeline dùng chung quyền quản trị production, một thay đổi pipeline hoặc token bị lộ có thể ảnh hưởng toàn bộ môi trường.

Tách ít nhất các vai trò sau khi kiến trúc cho phép:

- Build: đọc source cần thiết, tạo artifact và đẩy artifact vào registry được chỉ định.
- Release: xác minh artifact và tạo yêu cầu phát hành.
- Deploy: triển khai artifact đã được phê duyệt vào đúng môi trường.
- Infrastructure: thay đổi tài nguyên hạ tầng theo phạm vi module.
- Runtime: chỉ có quyền cần thiết để xử lý request và dữ liệu nghiệp vụ.

Dùng federated identity hoặc credential ngắn hạn cho runner. Giới hạn quyền theo repository, branch, environment và workflow. Bảo vệ secrets của production bằng approval gate và quyền truy cập riêng.

Không để service runtime có quyền sửa pipeline hoặc phát hành phiên bản mới của chính nó nếu không có yêu cầu kiến trúc rõ ràng.

## 13. Kiểm chứng quyền trước và sau thay đổi

Một thay đổi đặc quyền chỉ được xem là hoàn tất khi có bằng chứng rằng tác vụ hợp lệ tiếp tục hoạt động và hành động ngoài phạm vi bị từ chối.

Kiểm tra theo ma trận:

| Nhóm kiểm tra | Ví dụ | Kết quả mong đợi |
|---|---|---|
| Positive test | Đọc object trong prefix được cấp | Thành công |
| Negative test | Đọc object ở prefix khác | Bị từ chối |
| Negative test | Xóa object nguồn | Bị từ chối |
| Identity isolation | Dùng identity của service A truy cập tài nguyên riêng của B | Bị từ chối |
| Environment isolation | Identity staging truy cập tài nguyên production | Bị từ chối |
| Expiration | Dùng token sau thời hạn | Bị từ chối |
| Revocation | Dùng credential đã thu hồi | Bị từ chối |
| Runtime | Kiểm tra UID, capabilities và filesystem | Khớp baseline đã phê duyệt |
| Audit | Gọi thao tác được cho phép và bị từ chối | Có log đủ để truy vết |

Có thể dùng policy simulator, công cụ phân tích quyền, lệnh kiểm tra RBAC, truy vấn catalog của database và audit log của nền tảng. Mỗi công cụ có giới hạn riêng; kết quả mô phỏng cần được xác nhận bằng kiểm thử trong môi trường phù hợp.

Không thử thao tác phá hủy trên production để chứng minh quyền bị từ chối. Dùng môi trường kiểm thử hoặc request không gây thay đổi, chẳng hạn kiểm tra authorization trước khi thực thi thao tác.

## 14. Triển khai thay đổi an toàn

Thu hẹp quyền có thể làm gián đoạn một tác vụ ít xảy ra. Vì vậy, thực hiện theo từng bước có khả năng quan sát và khôi phục:

1. Ghi lại policy hiện tại, principal, tài nguyên và chủ sở hữu.
2. Xác định các thao tác hợp lệ bằng tài liệu, log, lịch job và xác nhận của owner.
3. Tạo policy mới với phạm vi nhỏ hơn; giữ lại bản cấu hình trước thay đổi trong hệ thống quản lý phiên bản.
4. Chạy kiểm tra tĩnh, policy simulation và positive/negative test.
5. Triển khai trên môi trường thấp hơn hoặc một workload canary.
6. Theo dõi lỗi authorization, job thất bại, retry, backlog và cảnh báo nghiệp vụ.
7. Mở rộng theo từng nhóm nhỏ khi có bằng chứng ổn định.
8. Thu hồi policy cũ, credential không còn dùng và role không còn owner.
9. Cập nhật inventory, runbook, sơ đồ luồng và thời điểm rà soát tiếp theo.

Nếu phát sinh lỗi, xác định đúng hành động bị từ chối và resource liên quan. Chỉ bổ sung quyền hẹp cho thao tác có căn cứ. Không khắc phục bằng cách gán lại role quản trị rộng vì cách đó che khuất nguyên nhân và khôi phục toàn bộ rủi ro ban đầu.

## 15. Rà soát liên tục và xử lý quyền ngoại lệ

Đặc quyền dịch vụ thay đổi theo phiên bản ứng dụng, dữ liệu, tích hợp và kiến trúc. Vì vậy, rà soát cần gắn với vòng đời service thay vì chỉ thực hiện một lần.

Các thời điểm nên kích hoạt rà soát:

- Tạo service hoặc principal mới.
- Thêm API, bucket, database, queue hoặc luồng dữ liệu mới.
- Thay đổi môi trường triển khai, tenant hoặc ranh giới tin cậy.
- Thêm quyền ghi, xóa, giải mã hoặc quản trị.
- Thay đổi owner, nhà cung cấp hoặc mô hình xác thực.
- Phát hiện credential bị lộ, truy cập bất thường hoặc service bị xâm phạm.
- Service ngừng hoạt động hoặc thay thế bằng thành phần khác.

Ngoại lệ phải có người phê duyệt, lý do, phạm vi, thời hạn hết hiệu lực, biện pháp giám sát và kế hoạch loại bỏ. Không biến ngoại lệ tạm thời thành policy thường trực. Cần có cơ chế cảnh báo trước khi hết hạn và xác minh rằng quyền đã được thu hồi.

Với quyền khẩn cấp, dùng break-glass account hoặc quy trình cấp quyền theo phiên có giám sát. Ghi lại người yêu cầu, người phê duyệt, mục đích, thao tác đã thực hiện và thời điểm thu hồi. Tài khoản khẩn cấp phải được bảo vệ và kiểm tra định kỳ.

## 16. Tình huống minh họa: thu hẹp quyền của dịch vụ xuất báo cáo

Một hệ thống có service `report-worker` chạy hàng ngày. Service đọc dữ liệu tổng hợp, tạo file CSV và gửi thông báo hoàn tất. Điều tra cấu hình cho thấy workload đang dùng một role có quyền đọc mọi bucket, ghi mọi object, xóa object, đọc secrets và sửa một số tài nguyên IAM.

**Phân tích nhiệm vụ**

- Đọc một view dữ liệu tổng hợp.
- Ghi file vào `reports-prod/exports/daily/`.
- Gửi thông báo vào queue `report-completed`.
- Đọc secret kết nối database được cấp riêng.
- Không cần xóa dữ liệu, quản lý bucket, đọc secret khác hoặc thay đổi IAM.

**Thiết kế sau khi thu hẹp**

- Tạo workload identity riêng cho `report-worker`.
- Cấp quyền đọc đúng view trong database.
- Cấp quyền ghi vào prefix xuất báo cáo.
- Cấp quyền gửi thông điệp vào một queue.
- Giới hạn quyền đọc một secret cụ thể.
- Chạy container bằng UID không đặc quyền, filesystem chỉ đọc và không cấp Linux capability.
- Giới hạn outbound tới database, queue endpoint và secret manager cần thiết.

**Kiểm chứng**

| Kịch bản | Kết quả cần đạt |
|---|---|
| Tạo báo cáo theo lịch | Thành công |
| Đọc view được chỉ định | Thành công |
| Ghi file vào prefix daily | Thành công |
| Ghi file vào prefix khác | Bị từ chối |
| Xóa file nguồn | Bị từ chối |
| Đọc secret của service khác | Bị từ chối |
| Sửa policy IAM | Bị từ chối |
| Gọi API quản trị không liên quan | Bị từ chối |

Sau khi kiểm thử, nhóm vận hành theo dõi ít nhất các chu kỳ chạy đại diện, bao gồm retry và tình huống xử lý lỗi. Khi xác nhận không còn phụ thuộc vào role cũ, nhóm thu hồi quyền rộng và cập nhật hồ sơ service.

Điểm quan trọng của tình huống này là chuyển yêu cầu nghiệp vụ thành các hành động cụ thể, sau đó ánh xạ từng hành động sang tài nguyên và principal. Nhờ vậy, nhóm có thể giải thích vì sao mỗi quyền tồn tại và chứng minh những hành động ngoài nhiệm vụ bị chặn.

## 17. Lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Dùng một service account cho nhiều ứng dụng | Khó truy vết và thu hồi; phạm vi ảnh hưởng lan rộng | Tách principal theo workload và môi trường |
| Dùng quyền quản trị để tránh lỗi permission | Mọi lỗi ứng dụng có thể trở thành lỗi quản trị | Xác định action/resource thực tế rồi cấp quyền hẹp |
| Chỉ xem policy khai báo | Bỏ sót quyền kế thừa hoặc mặc định | Kiểm tra quyền hiệu lực và role membership |
| Chỉ dựa vào log ngắn hạn | Bỏ sót tác vụ định kỳ hiếm gặp | Đối chiếu lịch nghiệp vụ và owner |
| Cấp wildcard vì tiện | Tăng khả năng truy cập ngoài phạm vi | Giới hạn resource, action và condition |
| Không tách quyền runtime với migration | Service thường trực có thể sửa schema | Dùng principal migration theo đợt phát hành |
| Credential dài hạn dùng chung | Khó thu hồi và dễ tái sử dụng | Workload identity, token ngắn hạn, secret riêng |
| Chỉ kiểm tra positive test | Không biết hành động ngoài phạm vi có bị chặn | Bổ sung negative test |
| Mở lại quyền quản trị khi có lỗi | Khôi phục rủi ro và che nguyên nhân | Cấp bổ sung đúng quyền gây lỗi, có thời hạn |
| Không có owner cho ngoại lệ | Quyền tạm thời tồn tại vô hạn | Gắn owner, hạn dùng và quy trình thu hồi |

## 18. Chỉ số theo dõi

Dùng chỉ số để quan sát xu hướng, không biến một con số duy nhất thành bằng chứng an toàn tuyệt đối.

- Tỷ lệ service có principal riêng và owner được xác định.
- Tỷ lệ service production không sử dụng quyền quản trị thường trực.
- Số policy có wildcard action hoặc resource và số ngoại lệ được phê duyệt.
- Số credential dài hạn, credential dùng chung và secret không có lịch xoay vòng.
- Số principal có quyền nhưng không có bằng chứng sử dụng trong cửa sổ quan sát đã chọn.
- Số quyền ngoại lệ quá hạn hoặc thiếu owner.
- Tỷ lệ service có positive test và negative test cho các quyền quan trọng.
- Thời gian từ khi service ngừng hoạt động đến khi credential và quyền được thu hồi.
- Số lỗi authorization phát sinh sau mỗi đợt thu hẹp quyền.

Cần phân loại theo mức độ rủi ro, loại dữ liệu và môi trường. Ví dụ, một quyền đọc dữ liệu công khai có mức tác động khác với quyền giải mã dữ liệu khách hàng hoặc sửa trust policy.

## 19. Checklist áp dụng

### Kiểm kê

- [ ] Service có owner và mục đích nghiệp vụ rõ ràng.
- [ ] Principal thực tế của service đã được xác minh.
- [ ] Đã kiểm tra quyền trên cloud, OS, container, database, network và secret.
- [ ] Đã xem quyền kế thừa và quyền hiệu lực.
- [ ] Đã đối chiếu log với lịch job và luồng xử lý lỗi.

### Thiết kế

- [ ] Danh tính được tách theo workload và môi trường.
- [ ] Resource được giới hạn cụ thể.
- [ ] Action chỉ bao gồm thao tác cần thiết.
- [ ] Condition và thời hạn được áp dụng khi phù hợp.
- [ ] Runtime không có quyền quản trị hoặc quyền hệ điều hành dư thừa.
- [ ] Credential được cấp riêng, bảo vệ và có vòng đời rõ ràng.
- [ ] Quyền CI/CD được tách khỏi quyền runtime.

### Kiểm chứng và vận hành

- [ ] Positive test xác nhận nhiệm vụ hợp lệ vẫn hoạt động.
- [ ] Negative test xác nhận thao tác ngoài phạm vi bị từ chối.
- [ ] Đã kiểm tra môi trường, tenant và danh tính khác.
- [ ] Có log để truy vết cả thao tác thành công và bị từ chối.
- [ ] Có kế hoạch triển khai, theo dõi và khôi phục.
- [ ] Ngoại lệ có owner, lý do và ngày hết hạn.
- [ ] Quyền cũ và credential không còn dùng đã được thu hồi.

## 20. Bài tập thực hành

**Bài tập 1: Lập bản đồ quyền**

Chọn một service trong môi trường kiểm thử. Liệt kê principal, resource, action, condition, nguồn cấp quyền và bằng chứng sử dụng. Đánh dấu những quyền chưa có căn cứ nghiệp vụ.

**Bài tập 2: Thiết kế policy tối thiểu**

Với service đọc dữ liệu tổng hợp và ghi file kết quả, hãy lập ma trận quyền theo database, object storage, queue, secret manager và runtime. Mỗi quyền phải gắn với một bước nghiệp vụ cụ thể.

**Bài tập 3: Kiểm thử từ chối**

Viết ít nhất ba trường hợp negative test: truy cập resource của service khác, thực hiện action không được cấp và sử dụng token hết hạn. Ghi nhận kết quả, log và cách xác định principal gây ra request.

**Bài tập 4: Kế hoạch thu hồi**

Chọn một quyền rộng đang tồn tại trong môi trường thử nghiệm. Đề xuất policy thay thế, cách kiểm thử, giai đoạn canary, tiêu chí rollback và bằng chứng để xóa quyền cũ.

**Tiêu chí hoàn thành**

Người học hoàn thành khi có thể giải thích nhiệm vụ của service, chỉ ra principal và quyền hiệu lực, đề xuất phạm vi quyền tối thiểu, chứng minh thao tác hợp lệ vẫn hoạt động, chứng minh thao tác ngoài phạm vi bị từ chối và mô tả được quy trình thu hồi quyền.

## Thuật ngữ

- **Principal:** Danh tính được hệ thống dùng để đánh giá quyền, chẳng hạn user, service account hoặc workload identity.
- **Workload identity:** Danh tính gắn với ứng dụng hoặc workload đang chạy, thường được xác thực bằng cơ chế ngắn hạn hoặc liên kết với môi trường thực thi.
- **Least privilege:** Nguyên tắc chỉ cấp quyền tối thiểu cần thiết để hoàn thành nhiệm vụ.
- **Effective permissions:** Tập quyền cuối cùng có thể sử dụng sau khi kết hợp các policy, role, group, binding và điều kiện.
- **RBAC:** Kiểm soát truy cập dựa trên vai trò.
- **Capability:** Quyền năng đặc biệt của tiến trình trên hệ điều hành Linux.
- **Break-glass access:** Cơ chế truy cập khẩn cấp được kiểm soát, ghi log và thu hồi sau khi sử dụng.
- **Negative test:** Kiểm thử xác nhận một hành động không được phép thực sự bị từ chối.

Tối thiểu hóa đặc quyền dịch vụ là một hoạt động liên tục. Mỗi service cần có danh tính rõ ràng, quyền gắn với nhiệm vụ, bằng chứng kiểm chứng và người chịu trách nhiệm rà soát. Khi các yếu tố này được duy trì cùng vòng đời phát triển và vận hành, một điểm xâm nhập sẽ có ít khả năng hơn để trở thành đường truy cập tới những tài nguyên không liên quan.

