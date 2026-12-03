# Tránh tài khoản root hoặc quyền toàn cục theo nguyên tắc Least Privilege

Một tài khoản có quyền **root**, **superuser**, **Owner**, **Administrator** hoặc quyền trên **toàn bộ tổ chức** có thể làm được nhiều việc vượt xa một nhiệm vụ thông thường. Nếu thông tin xác thực của tài khoản đó bị lộ, một lỗi ứng dụng xảy ra hoặc người vận hành chọn nhầm lệnh, phạm vi ảnh hưởng có thể trải rộng từ một tài nguyên sang cả hệ thống.

**Least Privilege (đặc quyền tối thiểu)** yêu cầu mỗi người dùng, tiến trình, dịch vụ và công việc tự động chỉ nhận **những quyền cần thiết để hoàn thành công việc được phép**, trên **đúng phạm vi tài nguyên** và **trong khoảng thời gian cần thiết**. Đối với module *Secure Design Principles*, đây là cách giảm bề mặt tấn công, hạn chế thiệt hại khi một ranh giới tin cậy bị vượt, hỗ trợ mặc định an toàn và phòng vệ chiều sâu ngay từ khâu thiết kế kiến trúc.

Bài học tập trung vào câu hỏi thực tế: **làm thế nào để không dùng root hoặc quyền toàn cục cho các hoạt động hằng ngày, trong khi vẫn có thể vận hành, triển khai và xử lý sự cố an toàn?**

## 1. Vì sao quyền root và quyền toàn cục cần được hạn chế?

Trong Linux/Unix, tài khoản **root** thường có UID 0 và quyền quản trị hệ điều hành rất rộng. Trong cơ sở dữ liệu, một **superuser** có thể vượt nhiều quy tắc phân quyền thông thường. Trong nền tảng cloud, tài khoản **root của tài khoản cloud** hoặc vai trò quản trị rộng có thể quản lý tài nguyên, chính sách truy cập và đôi khi cả cơ chế bảo vệ. Trong Kubernetes, vai trò **cluster-admin** có quyền điều hành trên phạm vi cụm.

Các khái niệm trên **không hoàn toàn tương đương**: root bên trong container không tự động là root trên host; quyền IAM cloud không phải quyền root hệ điều hành. Nhưng chúng cùng tạo ra câu hỏi cần đánh giá: **nếu danh tính này bị lạm dụng, có thể tác động tới những tài nguyên và chức năng nào?**

### Ba hậu quả thường gặp của quyền quá rộng

1. **Lan rộng phạm vi xâm nhập:** kẻ tấn công chiếm một tài khoản phục vụ báo cáo nhưng có thể đọc mọi bucket, thay đổi chính sách, xóa sao lưu hoặc tạo thêm tài khoản đặc quyền.
2. **Tăng hậu quả của sai sót:** một tác vụ dự kiến xóa tệp tạm nhưng chạy bằng root có thể xóa dữ liệu quan trọng hoặc thay đổi cấu hình hệ thống.
3. **Khó kiểm toán và thu hồi:** nhiều người dùng chung một tài khoản quản trị hoặc dịch vụ giữ token toàn cục khiến khó xác định ai đã làm gì, và việc thu hồi quyền làm gián đoạn nhiều chức năng không liên quan.

**Nguyên tắc thiết kế:** quyền phải được gắn với **mục đích nghiệp vụ**, thay vì cấp quyền mạnh vì “tiện”, “để tránh lỗi permission denied” hoặc “có thể cần sau này”.

## 2. Least Privilege gồm nhiều chiều

Đặc quyền tối thiểu không chỉ là chọn vai trò `viewer` thay cho `admin`. Một quyết định cấp quyền cần trả lời đủ những chiều sau:

| Chiều | Câu hỏi kiểm tra | Ví dụ quyền hẹp |
| --- | --- | --- |
| **Chủ thể (who)** | Danh tính người dùng, dịch vụ hay tác vụ nào thực sự cần quyền? | `report-exporter` có danh tính riêng, không dùng tài khoản của admin |
| **Hành động (what)** | Cần đọc, tạo, cập nhật, xóa hay quản trị chính sách? | Chỉ `read` và `create export`, không `delete` hoặc `grant permission` |
| **Tài nguyên (where)** | Quyền áp dụng cho dự án, thư mục, bảng, bucket hoặc tenant nào? | Chỉ thư mục `exports/approved/` của một kho được phép |
| **Thời gian (when)** | Quyền cần tồn tại trong bao lâu? | Quyền nâng cao hết hiệu lực sau một phiên xử lý đã phê duyệt |
| **Ngữ cảnh (under what conditions)** | Có cần MFA, thiết bị được quản lý, trạng thái công việc hoặc phê duyệt không? | Chỉ được xuất dữ liệu khi phiên thỏa chính sách xác thực và tác vụ đã duyệt |
| **Khả năng ủy quyền tiếp (delegation)** | Danh tính có được tạo hoặc cấp thêm quyền không? | Worker chỉ thực hiện công việc, không được tạo tài khoản quản trị |

Một dịch vụ có quyền đọc tất cả dữ liệu nhưng không được ghi **vẫn có quyền quá rộng** nếu nhiệm vụ chỉ cần đọc một nhóm bản ghi. Tương tự, quyền đúng tài nguyên nhưng không bao giờ hết hạn có thể không còn phù hợp khi công việc kết thúc.

### Phân biệt một số cơ chế liên quan

- **RBAC (Role-Based Access Control):** nhóm các quyền theo vai trò phục vụ nhiệm vụ, ví dụ “người xem báo cáo”, “người duyệt thanh toán”. Tránh các vai trò quá rộng chỉ vì dễ quản lý.
- **ABAC (Attribute-Based Access Control):** xét thêm thuộc tính như tổ chức, chủ sở hữu, trạng thái tài nguyên hoặc thời điểm. Thuộc tính ảnh hưởng quyền phải lấy từ nguồn tin cậy.
- **Scoped credentials:** token hoặc danh tính chỉ có quyền trên hành động/tài nguyên cần thiết; tránh một bí mật dùng chung cho mọi dịch vụ.
- **JIT/JEA (Just-In-Time/Just-Enough Administration):** chỉ cấp quyền quản trị cần thiết ở thời điểm cần, có thời hạn và giới hạn phạm vi.
- **Separation of Duties:** phân tách người đề nghị, người phê duyệt và người thực thi đối với thay đổi rủi ro cao, tránh một tài khoản có thể vừa tạo vừa tự duyệt mọi thao tác.

Các cơ chế trên có thể kết hợp. Tuy nhiên, việc có RBAC hoặc một hệ thống IAM chưa đủ chứng minh least privilege nếu vai trò mặc định vẫn là `Administrator` hoặc mọi dịch vụ đều được gán cùng một vai trò.

## 3. Những trường hợp dễ lạm dụng quyền toàn cục

| Bối cảnh | Thực hành cần tránh | Quyết định thiết kế phù hợp hơn |
| --- | --- | --- |
| Máy chủ Linux | Chạy web app hoặc worker lâu dài bằng root | Tài khoản hệ thống riêng, chỉ có quyền đọc/ghi trên thư mục và thiết bị cần thiết |
| Cloud | Dùng tài khoản root/owner cho công việc hằng ngày, nhúng access key toàn quyền vào ứng dụng | Danh tính workload riêng và vai trò IAM gắn với thao tác, tài nguyên được phép |
| Kubernetes | Chạy mọi workload với tài khoản `cluster-admin` hoặc service account mặc định được cấp nhiều quyền | Service account theo workload, RBAC namespace/resource/action, giới hạn đặc quyền container |
| Cơ sở dữ liệu | Web app kết nối bằng DB superuser, hoặc cùng một account có quyền sửa schema và đọc mọi bảng | Tách tài khoản migration và runtime; chỉ `SELECT/INSERT/UPDATE` trên bảng cần thiết |
| CI/CD | Pipeline build giữ quyền deploy production, thay IAM và xóa mọi tài nguyên | Tách quyền build/test/deploy, hạn chế theo môi trường và chỉ cho phép thay đổi cần thiết |
| Kho lưu trữ | Dịch vụ xử lý một thư mục được quyền đọc/xóa toàn bộ bucket | Chỉ cấp hành động và tiền tố đối tượng cần thiết; mặc định bucket riêng tư |
| Công cụ hỗ trợ | Nhân viên hỗ trợ được xem toàn bộ dữ liệu khách hàng để giải quyết một ticket | Quyền theo ticket/tenant, che dữ liệu nhạy cảm, thời hạn và dấu vết truy cập |
| Tác vụ định kỳ | Job sao lưu dùng một token có thể xóa cả dữ liệu và bản sao | Danh tính chuyên biệt, chỉ được ghi bản sao theo chính sách và tách quyền xóa |

**Chú ý:** Một hệ thống “chỉ đọc” vẫn cần giới hạn **những gì được đọc**. Với dữ liệu cá nhân hoặc dữ liệu nhiều tenant, quyền đọc toàn cục có thể gây hậu quả nghiêm trọng dù ứng dụng không có quyền sửa đổi.

## 4. Quy trình chuyển từ quyền toàn cục sang quyền tối thiểu

### Bước 1: Liệt kê tác vụ và dữ liệu thực sự cần

Phân tích từng luồng sử dụng:

1. **Ai thực hiện?** Người dùng cuối, service, worker, công cụ triển khai hay người vận hành.
2. **Làm gì?** Ví dụ `report.read`, `invoice.create`, `schema.migrate`, `secret.rotate`.
3. **Ở đâu?** Tenant, dự án, resource ID, bảng dữ liệu, bucket, namespace hoặc host.
4. **Khi nào?** Định kỳ, theo request, trong một cửa sổ triển khai hay khi xảy ra sự cố.
5. **Điều gì sẽ xảy ra nếu quyền bị lạm dụng?** Đọc dữ liệu chéo tenant, xóa bản ghi, lấy bí mật hoặc thay đổi kiểm soát truy cập.

Ghi nhận kết quả dưới dạng **ma trận chủ thể – hành động – tài nguyên – điều kiện**, thay vì chỉ mô tả một vai trò “backend” chung cho mọi công việc.

### Bước 2: Xác định ranh giới tin cậy

Ví dụ, trình duyệt không tin cậy gửi yêu cầu tới API; API có danh tính dịch vụ khi truy cập DB và kho đối tượng; pipeline CI/CD có quyền phát hành bản triển khai. Mỗi điểm chuyển giao phải có một danh tính và chính sách phù hợp.

Không cho client tự khai `role=admin` hoặc `tenantId` rồi xem là bằng chứng quyền. Tránh truyền nguyên token quản trị từ API sang hàng đợi hoặc worker nếu tác vụ chỉ cần đọc một tài nguyên. Quyền người dùng để **khởi tạo** tác vụ và quyền tài khoản dịch vụ để **thực thi** là hai quyết định khác nhau.

### Bước 3: Tạo danh tính và vai trò riêng theo nhiệm vụ

Tách ít nhất các loại danh tính:

- **Runtime:** đọc/ghi dữ liệu ứng dụng trong phạm vi nghiệp vụ.
- **Migration:** thay đổi schema hoặc cấu hình khi có quy trình phát hành, không có quyền hoạt động liên tục như runtime.
- **Deploy:** cập nhật phiên bản ứng dụng trong môi trường được phép, không mặc định có quyền đọc dữ liệu khách hàng.
- **Monitoring:** đọc metric/log cần thiết, không có quyền thay đổi tài nguyên sản xuất.
- **Emergency administration:** được kích hoạt theo quy trình riêng, giới hạn người sử dụng và thời hạn.

Một danh tính mạnh dùng chung cho cả năm mục đích làm mọi đường truy cập trở thành đường rủi ro cao. Tách trách nhiệm giúp giảm tác động khi một đường bị xâm nhập.

### Bước 4: Mặc định từ chối, cấp từng quyền cụ thể

Bắt đầu từ chính sách **không cho phép** và thêm quyền theo nhiệm vụ đã xác minh. Áp dụng điều kiện theo tenant, hành động, trạng thái, môi trường và thời gian khi thích hợp. Không coi lỗi tra cứu chính sách là cơ sở để tự nâng quyền.

Nếu một tác vụ báo thiếu quyền, hãy xác định **quyền nào thật sự cần và tại điểm nào**, rồi bổ sung đúng quyền đó. Không nên xử lý mọi lỗi `permission denied` bằng cách gán `admin` hoặc `*:*`.

### Bước 5: Giới hạn thời hạn và ngăn quyền tích tụ

Quyền cao cho thao tác bảo trì nên được cấp trong một khoảng thời gian đủ ngắn, gắn với danh tính cá nhân và yêu cầu công việc. Khi nhân viên đổi vai trò, dự án hoàn tất hoặc workload ngừng hoạt động, cần thu hồi quyền và credential tương ứng.

Sử dụng định danh workload hoặc token ngắn hạn khi nền tảng hỗ trợ; lưu bí mật ở cơ chế quản lý phù hợp thay vì đưa vào repository, log, biến môi trường bị công khai hoặc script dùng chung.

### Bước 6: Kiểm chứng và theo dõi quyền thực tế

Review cả danh sách quyền được cấp **và** hành vi thực tế trong điều kiện bình thường, khi một thành phần lỗi và khi có người cố tình gọi thao tác ngoài phạm vi. Bổ sung cảnh báo cho việc dùng quyền đặc biệt, quyền tăng đột biến và các thay đổi chính sách bất thường.

**Ma trận ví dụ cho ứng dụng báo cáo**

| Danh tính | Quyền cần cấp | Quyền cần bị từ chối | Giới hạn |
| --- | --- | --- | --- |
| `report-api` | Đọc metadata báo cáo thuộc tenant được xác minh | Xóa bucket, sửa IAM, migrate DB | API runtime |
| `report-exporter` | Đọc dữ liệu báo cáo trong phạm vi job hợp lệ; tạo tệp kết quả tại vùng cho phép | Đọc tenant khác, xóa bản sao, sửa policy | Worker theo job và tenant |
| `schema-migrator` | Thực hiện migration được duyệt | Đăng nhập xử lý request thường ngày | Chỉ trong phiên triển khai |
| `release-agent` | Cập nhật phiên bản ứng dụng tại môi trường xác định | Đọc dữ liệu khách hàng, cấp role IAM toàn cục | Quyền triển khai theo môi trường |
| `incident-admin` | Thao tác khắc phục được phê duyệt | Hoạt động tự do không có kiểm toán | Quyền tạm thời, nhận diện cá nhân |

## 5. Các ví dụ cấu hình thực tế

Những cấu hình dưới đây thể hiện **ý tưởng giới hạn quyền**; muốn dùng cho hệ thống thật phải đối chiếu nền tảng, phiên bản, quyền truy cập cần thiết, đường dẫn và yêu cầu vận hành cụ thể. Không sao chép nguyên mẫu để thay thế kiểm tra quyền của chính ứng dụng.

### 5.1. Linux: tiến trình ứng dụng chạy bằng danh tính riêng

Giả sử một worker định kỳ tạo báo cáo và chỉ cần ghi vào `/var/lib/report-worker`. Thay vì chạy cả ứng dụng với UID 0, cấu hình dịch vụ bằng tài khoản `report-worker` không có đặc quyền quản trị:

```ini
# Minh họa phần [Service] trong đơn vị systemd;
# tài khoản và thư mục cần được tạo/cấp quyền phù hợp khi triển khai.
[Service]
User=report-worker
Group=report-worker
WorkingDirectory=/opt/report-worker
ExecStart=/opt/report-worker/bin/worker

# Hạn chế tạo đặc quyền mới và vùng hệ thống có thể sửa.
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/report-worker
```

Các tùy chọn giảm quyền cần được kiểm thử trên phiên bản hệ điều hành và cấu hình triển khai đang dùng. Chỉ đặt `User=` chưa đủ để bảo vệ nếu thư mục chứa mã, khóa bí mật hoặc tài nguyên của tài khoản đó vẫn có quyền quá rộng. Cần xem **quyền tệp, group, socket, network, thiết bị, secret và các lệnh con** được tiến trình thực hiện.

Một thao tác bảo trì thực sự cần quyền hệ thống có thể được chạy bằng **cơ chế nâng quyền cụ thể** thay vì để toàn bộ web server thường trực chạy bằng root. Ví dụ, một người vận hành được kiểm soát có thể dùng `sudo` để thực hiện đúng lệnh được duyệt.

```bash
# Minh họa: kiểm tra danh tính và quyền trước khi bảo trì.
id
sudo -l

# Một lệnh quản trị cụ thể, chỉ khi chính sách sudo cho phép.
sudo systemctl restart report-worker.service
```

Không cấu hình `sudo ALL=(ALL) NOPASSWD: ALL` đại trà chỉ vì một thao tác khởi động lại dịch vụ. Khi cần cho phép lệnh cụ thể, phải đánh giá **cả đối số, môi trường, khả năng gọi shell con và khả năng sửa file thực thi**: một lệnh trông hẹp nhưng cho phép tùy ý chọn file cấu hình hoặc chạy chương trình khác vẫn có thể mở đường nâng quyền.

### 5.2. Container/Kubernetes: phân biệt UID và quyền cluster

Chạy tiến trình container với UID không phải 0 giúp giảm rủi ro trong nhiều tình huống, nhưng cần phân biệt hai lớp:

1. **Quyền trong container:** UID, Linux capabilities, khả năng leo thang quyền, đường dẫn ghi và quyền mount.
2. **Quyền điều khiển Kubernetes:** service account được phép đọc secret, tạo pod, sửa deployment, truy cập namespace hoặc toàn cluster.

Không chạy root trong container **không tự động** loại bỏ quyền cluster-admin nếu service account vẫn quá mạnh. Ngược lại, một tiến trình có UID 0 trong container cũng không mặc nhiên có toàn bộ đặc quyền của host; tác động thực tế còn phụ thuộc cách cô lập, mount, capabilities và cấu hình runtime.

Ví dụ cấu hình Pod cho một worker không cần truy cập Kubernetes API:

```yaml
# Minh họa cấu hình, cần bổ sung image/volume phù hợp workload.
apiVersion: v1
kind: Pod
metadata:
  name: report-worker
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: worker
      image: example/report-worker:1.0
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Nếu ứng dụng cần tạo tệp tạm, cung cấp **volume và đường dẫn ghi giới hạn** thay vì bỏ toàn bộ cơ chế bảo vệ. Nếu worker thực sự cần gọi Kubernetes API, cấp một service account riêng cùng Role/RoleBinding với **verb, resource và namespace** cần thiết; không mặc định dùng ClusterRoleBinding tới `cluster-admin`.

Ví dụ một role chỉ được **đọc thông tin ConfigMap** trong namespace, không cấp quyền liệt kê secret hoặc sửa workload:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: report-config-reader
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["report-settings"]
    verbs: ["get"]
```

Role này **chưa cấp quyền cho service account nào**; muốn sử dụng cần RoleBinding riêng tới đúng service account. Ví dụ chỉ biểu diễn một quyền hẹp, không ngụ ý ConfigMap là nơi thích hợp để lưu bí mật. Hãy kiểm tra quyền thực tế của danh tính chạy workload, nhất là khi có quyền kế thừa qua các binding khác.

### 5.3. Cloud IAM: giới hạn hành động và đối tượng

Giả sử dịch vụ chỉ cần **đọc tệp báo cáo đã duyệt** trong một prefix của object storage. Chính sách minh họa theo cú pháp IAM cho S3:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "ReadApprovedExportsOnly",
      "Effect": "Allow",
      "Action": ["s3:GetObject"],
      "Resource": [
        "arn:aws:s3:::example-report-bucket/exports/approved/*"
      ]
    }
  ]
}
```

Ý nghĩa:

- Chỉ cho phép hành động đọc đối tượng `GetObject`, không cho xóa, ghi hoặc thay đổi chính sách bucket.
- Resource gắn với **một prefix cụ thể** thay vì toàn bộ bucket hoặc mọi tài nguyên.
- Đây là ví dụ *allow* hẹp; khả năng truy cập thực tế còn chịu ảnh hưởng của resource policy, explicit deny, cơ chế kiểm soát của tổ chức, khóa mã hóa và các điều kiện khác.

Không tự thêm `s3:*` hoặc `Resource: "*"` chỉ vì xuất hiện lỗi phân quyền. Nếu cần `ListBucket` hoặc quyền với khóa mã hóa, hãy xác định **hành động cụ thể, loại resource tương ứng và điều kiện cần thiết**. Dùng danh tính workload và credential ngắn hạn phù hợp, tránh đưa khóa quyền rộng vào source code hoặc biến môi trường dùng chung.

**Với hệ thống đa tenant:** một prefix theo dịch vụ chưa chắc đủ bảo vệ chéo tenant. Cần thêm giới hạn theo tenant/tài nguyên ở điểm cấp quyền và kiểm soát dữ liệu, tránh để ứng dụng dùng cùng quyền đọc mọi tenant mà chỉ dựa vào biến đầu vào do client gửi.

### 5.4. Cơ sở dữ liệu: tách runtime khỏi superuser

Giả sử ứng dụng tạo báo cáo chỉ cần truy vấn một bảng tổng hợp đã xuất bản, còn migration thay đổi schema được thực hiện ở pipeline riêng. Tài khoản runtime không cần là superuser:

```sql
-- Minh họa PostgreSQL: thao tác GRANT do tài khoản quản trị có thẩm quyền.
-- report_runtime là vai trò LOGIN đã được tạo bằng quy trình riêng.
CREATE ROLE report_reader NOLOGIN;
GRANT USAGE ON SCHEMA reports TO report_reader;
GRANT SELECT ON TABLE reports.published_summary TO report_reader;
GRANT report_reader TO report_runtime;
```

Không cấp `SUPERUSER`, `CREATEDB`, `CREATEROLE`, quyền sửa schema hoặc quyền truy cập tất cả bảng cho runtime chỉ vì deployment từng cần migration. Với hệ thống đa tenant, quyền `SELECT` trên bảng vẫn có thể quá rộng: cần thiết kế **ủy quyền theo đối tượng và cách ly dữ liệu**, như giới hạn truy vấn và chính sách bảo vệ hàng dữ liệu khi phù hợp.

Ví dụ trên không tự tạo cơ chế phân tách tenant. Hơn nữa, hiệu lực của quyền còn phụ thuộc các grant khác, vai trò kế thừa và chính sách hiện có. Hãy kiểm tra **quyền hiệu dụng** thay vì chỉ nhìn vào các câu lệnh grant mới nhất.

### 5.5. CI/CD: phân tách build và triển khai

Một job kiểm thử pull request thường chỉ cần đọc mã và chạy test. Nếu cùng job đó giữ token deploy production, kẻ tấn công có thể tìm cách kích hoạt token qua script hoặc dependency chạy trong build.

Một thiết kế tốt hơn:

```mermaid
flowchart LR
    PR["Pull request / nguồn chưa tin cậy"] --> B["Job build & test<br/>quyền đọc tối thiểu"]
    B --> A["Artifact đã kiểm chứng"]
    A --> G{"Điều kiện release<br/>và phê duyệt"}
    G -->|"Đạt"| D["Job deploy<br/>danh tính riêng, quyền theo môi trường"]
    G -->|"Không đạt"| S["Dừng"]
    D --> P["Môi trường được phép"]
```

Quy trình triển khai không nên mang toàn bộ quyền của quản trị viên tài khoản cloud. Nếu deploy chỉ cần cập nhật một service, role deploy cần giới hạn đến service/môi trường đó; các quyền thay IAM, đọc dữ liệu khách hàng hoặc xóa sao lưu phải được xem xét độc lập. Khi cần cấp quyền tạm cho job, phải bảo đảm nguồn job được tin cậy, quy tắc phê duyệt phù hợp và credential không lộ vào log hoặc artifact.

## 6. Ví dụ xuyên suốt: xử lý báo cáo trong SaaS nhiều tổ chức

### Bối cảnh và rủi ro

Một sản phẩm SaaS phục vụ tổ chức A và B. Người dùng bấm “Xuất báo cáo”; API tạo job rồi một worker truy vấn dữ liệu, ghi tệp kết quả và cung cấp liên kết tải được kiểm soát.

**Thiết kế ban đầu rủi ro cao:** API và worker dùng chung một tài khoản cloud có quyền quản trị tất cả bucket; DB kết nối bằng superuser; job tự nhận `tenantId` do client gửi. Nếu worker bị khai thác hoặc một job bị sửa tham số, nó có thể đọc dữ liệu B, xóa các bucket hoặc thay đổi cấu hình để duy trì truy cập.

**Thiết kế theo least privilege:**

```mermaid
flowchart LR
    U["Người dùng / client"] -->|"Yêu cầu với session"| API["API: xác thực và quyền theo báo cáo"]
    API -->|"Job có chủ thể, tenant,<br/>tài nguyên và hành động"| Q["Hàng đợi"]
    Q --> W["Worker danh tính riêng"]
    W -->|"Quyền truy vấn hẹp"| DB[("Cơ sở dữ liệu được giới hạn")]
    W -->|"Chỉ tạo tệp tại vùng cho phép"| O[("Object storage riêng tư")]
    API -->|"Kiểm tra quyền tải"| O
    API --> L["Sự kiện bảo mật"]
    W --> L
```

Trong mô hình này:

1. **Người dùng:** phải được xác thực và có quyền xuất báo cáo cụ thể của tenant được phép; thông tin `tenantId` từ phiên đã xác minh, không từ cờ client tự khai.
2. **API:** có quyền tạo job và xem metadata cần thiết; không cần role quản trị tài khoản cloud hoặc xóa mọi tệp.
3. **Worker:** dùng danh tính riêng, chỉ được đọc nguồn dữ liệu và ghi kết quả thuộc phạm vi được ủy quyền; không dùng credential production của người vận hành.
4. **DB:** runtime không có quyền superuser và không thể tự sửa chính sách phân quyền; tầng dữ liệu cần hỗ trợ cách ly tenant theo kiến trúc.
5. **Storage:** riêng tư mặc định, không dùng tài khoản cấp quyền đọc/xóa toàn bộ khi chỉ cần ghi tệp kết quả vào vùng được phép.
6. **Đường tải tệp:** kiểm tra quyền của người nhận và phạm vi đối tượng; liên kết tạm thời (nếu dùng) có thời hạn, đối tượng và quyền phù hợp.

**Giới hạn của mô hình:** cấp quyền worker trên một bucket dùng chung vẫn có thể cho worker đọc chéo tenant nếu hệ thống không ràng buộc đủ điều kiện. Nên chọn thiết kế phân tách tenant và xác minh ranh giới ở mức dịch vụ hoặc dữ liệu. **Một role nhỏ hơn admin chưa chắc đã là đủ nhỏ.**

### Ma trận quyền trước và sau

| Chủ thể | Trước: quyền toàn cục | Sau: quyền theo nhiệm vụ | Lỗi được giới hạn |
| --- | --- | --- | --- |
| API | Quản trị cloud và truy cập DB toàn phần | Kiểm tra quyền người dùng, đọc metadata, tạo job | Lỗi API khó dẫn trực tiếp tới xóa backup hoặc đổi IAM |
| Worker | Quản trị mọi bucket, DB superuser | Quyền đọc dữ liệu báo cáo được phép, ghi kết quả tại vùng giới hạn | Credential bị lộ có phạm vi nhỏ hơn |
| Pipeline | Build và deploy bằng tài khoản owner | Build chỉ đọc; deploy tách môi trường và danh tính | Mã từ PR ít có đường dùng quyền production |
| Người hỗ trợ | Xem tất cả báo cáo mọi tổ chức | Chỉ xem tài nguyên của ticket được duyệt trong thời gian cần | Giảm khả năng truy cập nhầm, truy cập vượt nhu cầu |

**Bất biến có thể kiểm thử:** khi worker bị yêu cầu xóa bucket, tạo policy IAM hoặc đọc báo cáo tenant khác, hệ thống phải từ chối ở lớp thực thi quyền phù hợp. Khi API không thể kiểm chứng quyền người dùng, không được tạo job xuất dữ liệu nhạy cảm.

## 7. Khi nào quyền root hoặc quyền quản trị cao vẫn cần thiết?

Một số nhiệm vụ thực sự cần đặc quyền cao: cài đặt thành phần hệ thống, cấu hình nền tảng, khôi phục quyền quản trị sau sự cố hoặc sửa chính sách bị cấu hình sai. **Least privilege không cấm mọi hành động quản trị**; nó yêu cầu quyền mạnh được **giới hạn đúng nhiệm vụ, đúng người, đúng thời điểm và được kiểm soát**.

### Quy trình nâng quyền có kiểm soát

1. **Xác định nhiệm vụ:** mô tả thay đổi cần thực hiện và lý do quyền hiện tại không đủ.
2. **Chọn mức quyền hẹp nhất:** ưu tiên quyền trên một dịch vụ, namespace, tài nguyên hoặc tập lệnh được kiểm soát thay vì toàn bộ host, cluster hoặc tài khoản.
3. **Gắn với danh tính cá nhân:** dùng cơ chế nâng quyền có xác thực tương xứng và dấu vết cá nhân, không chia sẻ mật khẩu root hoặc một tài khoản admin chung.
4. **Cấp quyền tạm thời:** đặt thời điểm bắt đầu, hết hạn và phạm vi cho lần thao tác. Hạn chế khả năng tự gia hạn hoặc tự cấp thêm quyền.
5. **Thực thi và ghi nhận:** ghi ticket, phê duyệt nếu cần, hành động thực tế, thay đổi phát sinh và kết quả. Với lệnh nhạy cảm có thể dùng ghi nhận phiên theo chính sách tổ chức.
6. **Thu hồi và kiểm tra lại:** tự động hết hạn/thu hồi credential, xác nhận hệ thống trở về trạng thái mong muốn và kiểm tra không còn quyền dư thừa.

### Break-glass: tài khoản khẩn cấp khác tài khoản thường xuyên

**Break-glass** là cơ chế truy cập khẩn cấp khi đường quản trị thông thường không hoạt động, ví dụ lỗi hệ thống danh tính khiến đội vận hành không thể khôi phục dịch vụ. Một thiết kế phù hợp cần:

- Xác định **tình huống nào thực sự được dùng** và ai có quyền kích hoạt.
- Bảo vệ credential/thiết bị xác thực bằng phương thức tách biệt phù hợp mức rủi ro; tránh cất cùng nơi mà sự cố đang tác động.
- Giới hạn số lượng danh tính khẩn cấp và người có thể dùng; có giám sát, thông báo ngay khi kích hoạt và dấu vết điều tra.
- Có cách **xoay vòng/khôi phục credential** sau mỗi lần sử dụng; review các thay đổi mà tài khoản khẩn cấp đã thực hiện.
- Diễn tập định kỳ trong điều kiện được kiểm soát để bảo đảm dùng được khi hệ thống bình thường gặp sự cố.

Tài khoản break-glass không phải “admin dự phòng” để sử dụng mỗi khi quy trình cấp quyền theo nhiệm vụ mất vài phút. Ngược lại, **xóa hết đường quản trị khẩn cấp** mà không có phương án phục hồi cũng có thể khiến một sự cố bình thường thành gián đoạn kéo dài. Quyết định cần cân bằng khả năng phục hồi với việc không để lại đường đặc quyền thường trực dễ lạm dụng.

### Quyền toàn cục và trách nhiệm cá nhân

Đôi khi vai trò Owner của hệ thống cloud hoặc superuser DB cần tồn tại vì yêu cầu của nền tảng. Mục tiêu là **tránh dùng cho tác vụ hằng ngày**, bảo vệ truy cập và giảm tần suất dùng đến nó. Không suy diễn rằng chỉ cần “tắt đăng nhập root” đã xong: các tài khoản khác có quyền tương đương (ví dụ vai trò có thể tự gán admin) vẫn tạo rủi ro tương tự.

## 8. Không cấp quyền khi xảy ra lỗi

Thiết kế giới hạn quyền phải giữ nguyên khi một thành phần không hoạt động:

| Lỗi hoặc tình huống bất thường | Phản ứng không an toàn | Phản ứng theo Least Privilege và Fail Secure |
| --- | --- | --- |
| Policy service timeout | Cho phép truy cập để “tránh gián đoạn” | Từ chối/tạm hoãn thao tác cần quyền chưa xác minh; ghi nhận lỗi |
| Worker gặp `permission denied` | Chuyển ngay sang tài khoản root hoặc gắn role admin | Xác định hành động, tài nguyên và quyền thiếu; yêu cầu thay đổi có kiểm soát |
| Không đọc được vai trò người dùng | Mặc định `admin` hoặc `all-tenants` | Không cấp quyền mới; trả lỗi phù hợp, tránh lộ dữ liệu |
| Token tạm thời hết hạn | Tái sử dụng khóa quản trị dài hạn lưu trong code | Làm mới credential qua cơ chế danh tính được kiểm chứng, trong phạm vi job |
| Service account không gọi được API Kubernetes | Gán `cluster-admin` để xử lý nhanh | Xác định `verb/resource/namespace` thiếu, cấp Role/Binding hẹp |
| Nhân viên thiếu quyền sản xuất | Dùng chung tài khoản quản trị nhóm | Dùng quy trình truy cập có danh tính cá nhân, phê duyệt và thời hạn |
| Hệ thống kiểm toán lỗi | Bỏ kiểm tra quyền hoặc tắt kiểm toán vô thời hạn | Tiếp tục thực thi quyền; xử lý việc ghi audit theo ràng buộc đã thiết kế |

**Bất biến an toàn:** thiếu quyền hoặc lỗi khi xác minh quyền **không phải lý do để nâng quyền**. Nếu có tác vụ khẩn cấp cần quyền cao, phải đi qua quy trình khẩn cấp riêng, với phạm vi và trách nhiệm rõ ràng.

### Quyền cache và thu hồi

Tài khoản từng có quyền `read` không chắc còn quyền đó sau khi đổi vai trò. Nếu hệ thống cache kết quả `Permit`, cần quy định thời hạn, ngữ cảnh và cơ chế thu hồi. Với thao tác nhạy cảm, cân nhắc kiểm tra lại ngay trước thời điểm ghi hoặc phát dữ liệu. **Một quyền cũ trong cache không phải căn cứ mặc định để tiếp tục cho phép khi nguồn xác minh hiện tại lỗi.**

Các tác vụ bất đồng bộ cũng cần chính sách rõ: quyền được chốt lúc tạo job hay kiểm tra lại khi worker chạy? Nếu quyền bị thu hồi giữa hai thời điểm, hành vi phải được thiết kế trước và kiểm thử, đặc biệt với xuất dữ liệu, xóa hàng loạt hoặc hành động khó đảo ngược.

## 9. Kiểm tra quyền hiệu dụng thay vì chỉ nhìn cấu hình

Một vai trò được gán chính sách hẹp **vẫn có thể nhận quyền cao từ nơi khác**: nhóm người dùng, role kế thừa, policy gắn ở tài nguyên, quyền quản trị qua dịch vụ khác, cấu hình bucket hoặc quyền sửa chính role. Vì vậy, review phải tập trung vào **effective permissions (quyền hiệu dụng)**.

Hãy kiểm tra theo đường sử dụng thực tế:

- Tài khoản có thể **truy cập dữ liệu nào**, kể cả khi đi qua API/SDK hay tài nguyên trung gian?
- Có thể **thay đổi chính sách quyền**, tạo credential mới hoặc tự nâng quyền không?
- Có quyền **giả mạo danh tính/assume role** của một danh tính mạnh hơn không?
- Có thể **truy cập secret** chứa credential của tài khoản đặc quyền không?
- Có thể **sửa mã, container image, pipeline hoặc cấu hình** để chạy lệnh với quyền của một danh tính khác không?
- Nếu credential bị đánh cắp, có thể dùng nó từ ngữ cảnh khác với nhiệm vụ ban đầu không?

Ví dụ, một pipeline không được cấp `Administrator` nhưng có thể sửa hoàn toàn role IAM mà worker production sử dụng vẫn có thể trở thành đường nâng quyền gián tiếp. Một role chỉ được đọc secret nhưng secret lại chứa khóa DB superuser cũng không thật sự có “quyền thấp”.

### Ma trận kiểm thử quyền

| Kịch bản | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- |
| Worker đọc tài nguyên đúng nhiệm vụ, đúng tenant | Thành công | Truy xuất đúng dữ liệu được phép |
| Worker đọc dữ liệu tenant khác | Bị từ chối | Không trả bản ghi hoặc nội dung nhạy cảm |
| Worker thử xóa bucket hoặc sao lưu | Bị từ chối | Không có đối tượng bị xóa |
| Worker thử sửa chính sách IAM hoặc tạo admin | Bị từ chối | Không phát sinh thay đổi policy/tài khoản |
| Runtime DB thử `DROP TABLE` hoặc sửa schema | Bị từ chối | Schema không đổi |
| Runtime DB đọc bảng ngoài phạm vi nghiệp vụ | Bị từ chối | Không lấy được dữ liệu |
| Build job từ pull request thử dùng quyền deploy production | Bị từ chối | Không có credential deploy trong môi trường build |
| Nhân viên đã kết thúc phiên nâng quyền thử lại thao tác đặc quyền | Bị từ chối | Quyền đã hết hạn và được thu hồi thực tế |
| Quyền người dùng bị thu hồi trước khi job chạy | Theo chính sách thời điểm thực thi đã xác định | Job không vượt quá phạm vi quyền còn hợp lệ |
| Dịch vụ kiểm tra chính sách lỗi | Không mở quyền | Không có tác dụng phụ trên tài nguyên nhạy cảm |

Với thao tác ghi/xóa, cần kiểm tra **trạng thái dữ liệu sau thử nghiệm**, không chỉ mã lỗi trả về. Với quyền đọc, kiểm tra cả response, liên kết tải, cache và đường truy cập khác. Các kịch bản nên sử dụng tài nguyên giả lập hoặc môi trường kiểm thử, với danh tính tương đương vai trò thật nhưng không làm thay đổi dữ liệu production.

### Ví dụ kiểm thử minh họa

```ts
// Mã giả, chỉ minh họa yêu cầu; không ràng buộc vào một SDK cụ thể.
test("worker không được xóa backup", async () => {
  const worker = identities.as("report-exporter");
  const backup = fixtures.backup("protected-backup");

  const result = await storage.tryDelete(worker, backup);

  expect(result.allowed).toBe(false);
  expect(await storage.exists(backup)).toBe(true);
});

test("quyền nâng cao hết hạn sau phiên bảo trì", async () => {
  const operator = identities.as("maintenance-operator");
  await privileges.issueScopedGrant(operator, {
    action: "service.restart",
    resource: "report-worker",
    expiresAt: clock.afterMinutes(15)
  });

  clock.advanceMinutes(16);

  const decision = await privileges.evaluate(operator, {
    action: "service.restart",
    resource: "report-worker"
  });
  expect(decision).toBe("DENY");
});
```

Việc tạo một grant có thời hạn chưa bảo đảm mọi phiên hoặc token cũ đều bị vô hiệu ngay lập tức. Kiểm thử cần đánh giá **hiệu lực thực tế của thu hồi**, thời hạn session, cơ chế cache và đường ủy quyền gián tiếp trong nền tảng được dùng.

## 10. Phát hiện quyền dư thừa và xử lý privilege drift

**Privilege drift** là hiện tượng quyền tăng dần theo thời gian, dù nhiệm vụ không đổi: khi sửa lỗi hệ thống, người vận hành thêm một quyền rộng, dịch vụ đổi vai trò nhưng quyền cũ không bị bỏ hoặc nhóm được gắn thêm role vì tiện.

Để hạn chế:

1. **Inventory danh tính và quyền:** biết service account, role IAM, tài khoản DB, credential CI/CD và tài khoản quản trị nào còn hoạt động.
2. **Quyền gắn với người sở hữu:** mỗi danh tính/role có người hoặc nhóm chịu trách nhiệm, mục đích nghiệp vụ và phạm vi được mô tả.
3. **Quyền dưới dạng cấu hình có review:** thay đổi grant/RBAC/IAM được version hóa và kiểm tra, phát hiện quyền wildcard mới hoặc quyền có khả năng tự nâng cấp.
4. **Review định kỳ và theo sự kiện:** đánh giá khi hệ thống thay đổi, khi nhân sự chuyển vai trò, khi service nghỉ hoạt động và sau sự cố.
5. **Bằng chứng sử dụng quyền:** quyền hiếm khi sử dụng là tín hiệu cần xem lại, nhưng không tự xóa nếu đó là quyền phục hồi khẩn cấp đã được thiết kế.
6. **Cảnh báo thay đổi bất thường:** phát hiện tài khoản runtime bỗng nhận quyền quản trị, tạo khóa dài hạn hoặc có thay đổi trust policy.
7. **Thu hồi từng bước có thể kiểm chứng:** thử trên môi trường phù hợp, giám sát lỗi nghiệp vụ và loại bỏ grant không cần thiết mà không tạo đường tắt `admin` khi có sự cố.

Các chỉ số gợi ý gồm: tỷ lệ workload dùng danh tính riêng; số role có quyền wildcard; số tài khoản root/owner được sử dụng cho tác vụ thường kỳ; số credential dài hạn không còn chủ sở hữu; thời gian tồn tại của quyền JIT; tỷ lệ kiểm thử “deny” thành công; số ngoại lệ quyền cao đã quá hạn chưa thu hồi. **Đếm số role ít không chứng minh an toàn** nếu những role đó đều có quyền toàn cục.

## 11. Những nhầm lẫn thường gặp

| Nhầm lẫn | Vì sao sai | Cách kiểm tra |
| --- | --- | --- |
| “Chỉ cần tránh tên tài khoản root.” | Vai trò khác có quyền tương đương vẫn làm tăng phạm vi thiệt hại | Kiểm tra quyền hiệu dụng và đường nâng quyền |
| “Read-only là least privilege.” | Quyền đọc toàn bộ tenant hoặc secret vẫn có thể quá rộng | Kiểm tra phạm vi dữ liệu và điều kiện truy cập |
| “Container không chạy root nên hoàn toàn an toàn.” | Service account, mount, capabilities và quyền host/cluster có thể còn rộng | Kiểm tra cả runtime, Kubernetes RBAC, dữ liệu và mạng |
| “Dùng chung tài khoản admin giúp dễ audit.” | Mất khả năng gắn hành động với danh tính cá nhân | Danh tính riêng, dấu vết và quyền theo phiên |
| “Mọi lỗi permission đều sửa bằng admin.” | Che giấu thiết kế quyền sai và tạo đường tấn công mới | Xác định đúng action, resource và điều kiện bị thiếu |
| “Quyền tạm cấp là an toàn.” | Token có thể được dùng lại hoặc quyền không bị thu hồi hiệu quả | Thử sau hết hạn, kiểm tra cache/session và thu hồi |
| “Có kiểm tra quyền ở frontend là đủ.” | Người dùng có thể gọi API trực tiếp | Kiểm tra tại backend và điểm thực thi dữ liệu |
| “Một role nhỏ hơn admin là đã tối thiểu.” | Role có thể đọc nhiều tài sản, tự nâng quyền hoặc nhận grant kế thừa | Rà soát theo nhiệm vụ và toàn bộ quyền hiệu dụng |

## 12. Bài tập thực hành: thay thế tài khoản toàn cục

**Bối cảnh:** Một đội triển khai hệ thống quản lý tài liệu có API, worker xử lý tệp, DB và object storage. Hiện tại:

- API kết nối DB bằng tài khoản superuser.
- Worker dùng credential cloud có quyền `*` trên mọi tài nguyên.
- CI build pull request và deploy production với cùng một token.
- Nhân viên hỗ trợ dùng tài khoản `admin-shared` để xử lý mọi yêu cầu của khách hàng.
- Một số nhiệm vụ phục hồi khẩn cấp cần quyền quản trị nhưng chưa có quy trình riêng.

**Yêu cầu:**

1. Lập ma trận **chủ thể – hành động – tài nguyên – thời gian – điều kiện**, tối thiểu cho API, worker, pipeline và nhân viên hỗ trợ.
2. Nêu **hai ranh giới tin cậy** mà việc dùng tài khoản toàn cục làm tăng nguy cơ lan rộng xâm nhập.
3. Đề xuất cách thay tài khoản DB superuser của runtime bằng quyền hẹp; phân biệt quyền thực thi nghiệp vụ với quyền migration.
4. Thiết kế quyền cloud cho worker chỉ xử lý tệp thuộc phạm vi được phép; nêu cách chặn đọc chéo tenant và xóa bucket ngoài nhiệm vụ.
5. Tách quyền build với deploy production; xác định cách bảo vệ và cấp credential cho pipeline.
6. Đề xuất luồng truy cập hỗ trợ theo từng ticket và phương án **break-glass** cho tình huống dịch vụ danh tính không hoạt động.
7. Viết ít nhất **sáu kịch bản kiểm thử** gồm cả thao tác hợp lệ, vượt quyền, quyền hết hạn và lỗi dịch vụ chính sách.

**Gợi ý đối chiếu:** API không cần quyền quản trị schema để đọc/ghi bản ghi nghiệp vụ; tài khoản migration được kích hoạt trong quy trình phát hành. Worker cần danh tính chuyên biệt và chính sách theo hành động/tài nguyên, không nên có quyền xóa toàn bộ lưu trữ. Build không được tự dùng credential deploy production; quyền triển khai gắn với môi trường và điều kiện phát hành. Nhân viên hỗ trợ nên có quyền theo yêu cầu được duyệt, có thời hạn và dấu vết cá nhân. Break-glass cần bảo vệ credential, thông báo khi dùng và thu hồi/kiểm tra sau sử dụng.

## 13. Checklist đánh giá quyết định kiến trúc

Trước khi triển khai một chức năng hoặc workload, hãy trả lời:

1. **Tác vụ nào** buộc danh tính này cần quyền và **tài nguyên nào** nằm trong phạm vi?
2. Danh tính có quyền `root`, `admin`, `superuser`, `cluster-admin` hoặc `*` không? Nếu có, điều gì chứng minh chúng cần thiết và có thể thu hẹp thế nào?
3. Có thể tách **runtime, deploy, migration, monitoring và emergency** thành các danh tính/role riêng không?
4. Quyền được cấp trong **bao lâu**? Thu hồi hoặc hết hạn có được thực thi thực tế không?
5. Có đường **nâng quyền gián tiếp** qua policy, secret, pipeline, service account hoặc assume-role không?
6. Nếu một credential bị lộ, **phạm vi thiệt hại tối đa** theo dữ liệu, môi trường và hành động là gì?
7. Nếu authorization hoặc hệ thống cấp credential lỗi, ứng dụng có **fail secure**, hay tự chuyển sang quyền toàn cục?
8. Có kiểm thử rõ **quyền được phép** và **quyền phải bị từ chối**, kể cả khi chạy qua job bất đồng bộ không?
9. Ai chịu trách nhiệm review quyền, theo dõi thay đổi và xử lý ngoại lệ?
10. Đường khôi phục khẩn cấp có được thử nghiệm và giám sát mà không trở thành tài khoản hằng ngày không?

## Ghi nhớ

**Tránh tài khoản root hoặc quyền toàn cục** là quyết định thiết kế nhằm giảm phạm vi thiệt hại và bảo đảm mỗi danh tính chỉ có khả năng thực hiện nhiệm vụ của mình. Áp dụng least privilege bằng **quyền theo chủ thể, hành động, tài nguyên, thời gian và ngữ cảnh**; tách danh tính theo chức năng, giới hạn quyền hiệu dụng, xử lý lỗi theo hướng không nâng quyền và chỉ sử dụng quyền quản trị mạnh qua quy trình có kiểm soát. Một thiết kế chỉ đáng tin khi các quyền bị cấm được **chứng minh bằng kiểm thử**, quyền hết hạn được thu hồi thực tế và các đường nâng quyền gián tiếp đã được xem xét.
