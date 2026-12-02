# Security Center và quản lý tình trạng bảo mật máy chủ trên Alibaba Cloud

## 1. Mục tiêu và bài toán vận hành

Trong module `CLOUD_PROVIDERS_ALIBABA`, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud qua tài khoản, phân quyền RAM, VPC, ECS, OSS, cơ sở dữ liệu, container, serverless và các dịch vụ sự kiện. Mỗi tài nguyên có cấu hình bảo mật riêng. Ngay cả khi ứng dụng đang hoạt động ổn định, một máy chủ có thể chứa lỗ hổng hệ điều hành, cấu hình SSH yếu, tiến trình bất thường hoặc agent bảo mật ngừng hoạt động.

**Alibaba Cloud Security Center** là nền tảng quản lý bảo mật cho tài sản cloud, cung cấp khả năng khám phá rủi ro, kiểm tra cấu hình, giám sát mối đe dọa và hỗ trợ xử lý sự cố. Bài học nằm trong chương **Bảo vệ hạ tầng và ứng dụng**, tập trung vào **quản lý tình trạng bảo mật máy chủ** (*server security posture*): biết máy nào đang được bảo vệ, máy nào có rủi ro, rủi ro quan trọng nhất là gì và đã khắc phục thực sự hay chưa.

Sau bài học, người học có thể:

1. Phân biệt **agent, phạm vi bản quyền bảo vệ, kiểm tra baseline, quản lý lỗ hổng, CSPM và cảnh báo xâm nhập**.
2. Tổ chức kiểm kê ECS và host liên quan, kiểm tra Security Center agent online, xử lý trường hợp thiếu agent hoặc ngoại tuyến.
3. Đọc security score, danh sách host có rủi ro và xây quy trình ưu tiên remediation theo mức phơi lộ, khả năng khai thác và tác động kinh doanh.
4. Lập chính sách baseline host, phát hiện lỗ hổng Linux/Windows và phối hợp kiểm tra sai cấu hình cloud.
5. Phân loại cảnh báo bảo mật, điều tra có chứng cứ, khắc phục có kiểm soát, quét xác minh và tránh whitelist sai.
6. Đo mức độ bao phủ host, thời gian xử lý lỗ hổng/cảnh báo, tình trạng cập nhật và chi phí bảo vệ.

**Tình huống xuyên suốt:** ứng dụng Java `order-api` chạy trên nhiều ECS trong VPC và một số node ACK. ECS có Security Group chỉ mở cổng cần thiết, cơ sở dữ liệu ở mạng riêng và OSS lưu đối tượng. Nhóm muốn quản lý một **baseline chuẩn**, phát hiện máy chưa cài agent, ưu tiên vá OpenSSH/OS package, điều tra đăng nhập bất thường và kiểm soát chi phí khi ECS auto scaling.

> **Phạm vi:** ví dụ cấu hình, ngưỡng và thông số dưới đây phục vụ học tập. Tính năng, quyền, chi phí, console và khả năng quét thực tế phụ thuộc edition, model thanh toán, region, hệ điều hành và agent. Không coi hình ảnh Security Score màu xanh là bằng chứng hệ thống không còn lỗ hổng.

## 2. Mô hình bảo mật: tài sản, phát hiện, ưu tiên và xác minh

```mermaid
flowchart LR
    A["ECS / host ACK / máy chủ khác"] --> B["Asset Center: phát hiện & nhóm"]
    A --> C["Security Center agent / agentless khi hỗ trợ"]
    C --> D["Vulnerability, baseline, malware, hành vi"]
    B --> E["Hồ sơ bảo mật máy chủ"]
    D --> E
    F["CSPM: cấu hình RAM/VPC/OSS/RDS..."] --> E
    E --> G["Ưu tiên theo rủi ro & tác động"]
    G --> H["Backup, change, patch, hardening"]
    H --> I["Verify / rescan / kiểm tra nghiệp vụ"]
    I --> J["Metrics, notifications, audit"]
    J --> G
```

Một quy trình có thể kiểm toán cần trả lời các câu hỏi:

- **Inventory:** có bao nhiêu máy chủ thực sự đang chạy, ai sở hữu, có Internet exposure hay không?
- **Coverage:** bao nhiêu máy có agent online **và** cấp bảo vệ đúng edition/level? Máy tắt hoặc nằm ngoài scope được phân loại ra sao?
- **Detection:** điểm yếu nào là OS vulnerability, application vulnerability, baseline misconfiguration hoặc dấu hiệu bị xâm nhập?
- **Risk:** tài sản có quan trọng không, có nằm sau Security Group/private network không, CVE đã bị khai thác thực tế chưa, hậu quả là gì?
- **Remediation:** ai sửa, sao lưu ở đâu, dự kiến gián đoạn bao lâu, đã test và rollback được chưa?
- **Verification:** Security Center quét lại xác nhận trạng thái, ứng dụng vẫn đạt health check, không phát sinh regressions?

### 2.1. Phân biệt các năng lực quan trọng

| Năng lực | Phát hiện hoặc quản lý | Đầu ra | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Asset Center / Host Assets** | Máy chủ, nhóm, tag, trạng thái agent, exposed/unprotected | Danh mục tài sản và tình trạng bảo vệ | Asset có tên trong console không có nghĩa đã có agent online |
| **Host security / CWPP** | Tiến trình, malware, login bất thường, web shell và host threats theo edition | Alert, dấu vết tiến trình, hành động xử lý | Phụ thuộc agent, level, OS, kết nối và license |
| **Vulnerability Management** | CVE và điểm yếu của hệ điều hành/ứng dụng theo loại hỗ trợ | Danh sách ảnh hưởng, độ nghiêm trọng, hướng vá | Không bảo đảm phát hiện mọi CVE hoặc tự vá được |
| **Baseline Risk Check** | Mật khẩu yếu và cấu hình OS/middleware/container theo rule | Failed/passed check và hướng hardening | Số item và quyền fix khác nhau theo edition/CSPM |
| **CSPM** | Sai cấu hình cloud resource, identity, network, data và attack path khi có | Configuration risks, lời khuyên sửa | Có thể cần service-linked role và tính phí riêng |
| **Security Score** | Chỉ số tổng hợp từ rủi ro/alert/phát hiện | Xu hướng quản trị bảo mật | Không thay cho risk register hoặc penetration test |
| **Notifications** | Cảnh báo đã phát hiện đúng điều kiện chính sách | Email, internal message, DingTalk hoặc kênh hỗ trợ | Không mặc định gửi mọi loại alert/mọi độ nghiêm trọng |

**Điểm khác biệt:** Security Group, RAM, WAF, Cloud Firewall, backup/snapshot, encryption và kiểm thử ứng dụng giải quyết những lớp rủi ro khác. Security Center giúp nhìn thấy, phát hiện và xử lý nhiều vấn đề, **không tự thay thế** các kiểm soát bảo mật đó.

### 2.2. Agent và khả năng quét không cần agent

**Agent** là thành phần nhỏ chạy bên trong OS, thu thập dữ liệu tiến trình, network, đăng nhập và hỗ trợ thực thi nhiệm vụ quét/khắc phục mà phiên bản dịch vụ cho phép. Một số chức năng tăng cường dùng plugin; trên Linux, tiến trình bảo vệ phải có đặc quyền cao để theo dõi hành vi ở tầng hệ điều hành.

**Agentless** là cách đánh giá bảo mật không yêu cầu cài agent cho một số loại tài sản/tác vụ được dịch vụ hỗ trợ. Dù hữu ích để bao phủ tài sản chưa thể cài agent, agentless **không phải** bản thay thế 1:1 cho mọi khả năng giám sát hành vi theo thời gian thực và hành động phản ứng của host agent.

Với ACK, cần phân biệt **OS của ECS node**, **container runtime**, **Kubernetes cluster**, **container image** và **Pod/workload**. Có agent trên node ECS không mặc nhiên có đầy đủ **container threat detection, image scanning hoặc Kubernetes posture**; các chức năng này có entitlement và điều kiện riêng.

## 3. Phạm vi, edition và ranh giới trách nhiệm

### 3.1. Những loại server cần theo dõi

- **ECS public-facing:** web/API host, bastion hoặc jump host; ưu tiên vì có thể lộ ra Internet.
- **ECS internal:** application, worker, cache/database tự quản lý; vẫn có nguy cơ lateral movement trong VPC.
- **ACK worker node chạy trên ECS:** theo dõi host OS, kết hợp container/Kubernetes security nếu edition hỗ trợ.
- **On-premises hoặc server cloud khác:** có thể dùng phương pháp cài agent/tích hợp được hỗ trợ; xác minh tài khoản, mạng và ủy quyền riêng.
- **Ephemeral/Auto Scaling Group instance:** phải có quy trình đưa vào inventory và bảo vệ khi scale-out, không dựa vào danh sách tĩnh.
- **Managed services như RDS/OSS:** kiểm tra posture cấu hình thông qua CSPM và tính năng sản phẩm; **không cài host agent** vào OS do nhà cung cấp quản lý.

### 3.2. Bật chức năng và chi phí theo phiên bản

Security Center có **subscription** theo edition, **pay-as-you-go** theo level/tính năng và các dịch vụ gia tăng. Danh sách edition subscription gồm **Anti-virus, Advanced, Enterprise, Ultimate** cùng các gói bổ sung. Khả năng dùng, quota và giá thực tế thay đổi theo loại thanh toán.

Ví dụ về *phạm vi* (mang tính định hướng, phải xem bảng tính năng hiện hành):

| Nhóm | Nhu cầu điển hình | Cần xác minh |
| --- | --- | --- |
| Basic / Free | Xem tình trạng và các kiểm tra/cảnh báo cơ bản | Không mặc định có xử lý alert hoặc vá lỗ hổng đầy đủ |
| Anti-virus | Chống malware ở host | Một số baseline check và remediations cần add-on |
| Advanced | Bảo vệ host và vulnerability/baseline cơ bản | Chính sách baseline có thể chỉ gồm mật khẩu yếu và rule mặc định |
| Enterprise | Host security nâng cao, baseline hệ điều hành/middleware | Container-specific checks có thể không bao gồm |
| Ultimate | Nhu cầu host + container/Kubernetes security rộng hơn | Kiểm tra quota, loại tài sản, tính năng thực tế |
| Agentic CSPM/feature add-on | Cloud configuration risk, baseline, attack path theo phạm vi mua | Có thể cần ủy quyền service-linked role và tính phí riêng |

**Không cấp thêm bảo vệ chỉ dựa trên việc agent Online.** Trạng thái online cho biết agent liên lạc được; authorization/edition/level quyết định tính năng nào đang bảo vệ máy. Khi số lượng ECS tăng tự động, kiểm tra đủ capacity entitlement hoặc cơ chế burst/pay-as-you-go đã chọn.

**Lưu ý cập nhật 2026:** các mục baseline được quản lý trong khu vực **Risk Governance → CSPM / Baseline Risk** ở giao diện mới; một số tài liệu hoặc account cũ dùng tên mục khác. Luôn ưu tiên menu thực tế của tenant.

### 3.3. Shared responsibility

Alibaba Cloud vận hành cơ sở hạ tầng cloud; người sử dụng vẫn chịu trách nhiệm về tài khoản RAM, cấu hình VPC/Security Group, OS và package tự quản, mã ứng dụng, dữ liệu, secret và quy trình patching theo loại sản phẩm. Nếu phát hiện baseline yếu, Security Center **cảnh báo và hỗ trợ**, nhưng nhóm sở hữu máy vẫn phải đánh giá rủi ro và phê duyệt thay đổi.

## 4. Kiểm kê tài sản và thiết lập security baseline

### 4.1. Xây inventory đủ thông tin để ra quyết định

Trong **Security Center Console → Asset Center → Host**, chọn đúng vùng tài sản (thường phân theo **Chinese Mainland / Outside Chinese Mainland**), xem **Server** và các nhóm:

- **All Servers / At Risk:** tổng máy và máy có cảnh báo/lỗ hổng/baseline risk.
- **Unprotected:** agent offline, paused hoặc máy ở trạng thái không thể bảo vệ.
- **Unauthorized:** máy chưa có authorization/level bảo vệ theo mô hình thanh toán.
- **Exposed:** máy có khả năng giao tiếp qua Internet theo đánh giá của sản phẩm.
- **Shutdown:** máy đã tắt; không cộng vào tỷ lệ agent-online của máy đang hoạt động nếu metric đã loại trừ.

Ghi inventory chuẩn theo sơ đồ:

```text
asset_id             : i-xxxxxxxx
region               : ap-southeast-1
environment          : production
application          : order-api
owner_team           : java-platform
business_criticality : high
public_exposure      : no
asset_group          : production-app
os_family            : Alibaba Cloud Linux
agent_status         : online
security_authorized  : yes
last_scan_utc        : <actual scan time>
risk_owner           : <on-call team/role>
patch_window         : Sunday maintenance window
```

Đây là **template nhập liệu**, không phải output từ API thật. Chỉ lưu thông tin cần quản trị, không ghi mật khẩu/IP nội bộ nhạy cảm vào báo cáo công khai.

### 4.2. Vì sao cần group và tag?

Server group và tag giúp áp dụng policy đúng tập tài sản: theo `environment`, `team`, `criticality`, `public/private`, `os-family` hoặc thời hạn bảo trì. Ví dụ:

| Nhóm | Chính sách | Người phê duyệt |
| --- | --- | --- |
| `prod-public` | Agent online; quét vulnerability/baseline; alert 24/7 | Security + owner ứng dụng |
| `prod-internal` | Agent online; quét theo lịch; theo dõi lateral movement | Chủ hệ thống và security |
| `staging` | Thử patch/hardening trước prod | DevOps/SRE |
| `autoscaling-ephemeral` | Agent xuất hiện khi boot, license và group tự áp dụng | Platform team |
| `legacy-exception` | Exception có thời hạn, compensating controls | Security risk owner |

Một máy thuộc nhóm `staging` không nên được miễn bảo mật chỉ vì không phục vụ khách hàng. Chỉ nên giảm độ ưu tiên có chứng cứ; tài khoản thử nghiệm có secret thật vẫn có rủi ro cao.

### 4.3. Security Score là chỉ báo, không phải mục tiêu tuyệt đối

Security Center hiển thị **Security Score từ 0 đến 100**, dựa trên các yếu tố như alert, vulnerability và configuration flaws. Có thể chỉnh trọng số trừ điểm theo nhu cầu tổ chức. Điểm cao thường phản ánh ít rủi ro được công cụ phát hiện hơn, nhưng:

- Không bảo đảm phần mềm không có lỗ hổng chưa được biết hoặc zero-day.
- Có thể bị ảnh hưởng nếu edition không bật đủ kiểm tra, agent offline hoặc asset chưa vào inventory.
- Không thay thế mức độ phơi lộ, mức quan trọng kinh doanh và bằng chứng kiểm soát.
- Tăng điểm bằng cách **Ignore/Whitelist** không đồng nghĩa rủi ro đã được loại bỏ.

Dùng score để nhận biết xu hướng, còn quyết định phải dựa trên **asset coverage, risk register và việc kiểm chứng thực tế**.

## 5. Cài và kiểm tra Security Center agent trên ECS

### 5.1. Chọn cách cài phù hợp

| Trường hợp | Phương án | Ghi chú |
| --- | --- | --- |
| ECS mới | Chọn **Security Hardening** khi tạo instance nếu image/region hỗ trợ | Agent có thể được cài tự động; vẫn phải kiểm tra Online |
| ECS hiện có, VPC và Cloud Assistant | **One-click install** từ Security Center | Không cần đăng nhập host; cần điều kiện OS/region/Cloud Assistant |
| Host khác hoặc ECS không đáp ứng one-click | **General installation** với lệnh do console sinh | Cần quyền admin/root, endpoint mạng và install token hợp lệ |
| Môi trường proxy/private/không Internet | Cách cài cho network phức tạp theo tài liệu | Xác minh domain, route egress, proxy và TLS |
| Nhiều ECS từ custom image | Quy trình image/batch installation riêng | Tránh nhân bản agent ID đã đăng ký |

**Không lấy script agent từ blog hoặc đường dẫn lạ.** Lệnh cài thường có key/token đăng ký và hạn sử dụng; chỉ sao chép từ **console chính chủ**, truyền qua kênh an toàn và không commit vào Git, image, user data công khai hay log CI.

### 5.2. Quy trình one-click trên ECS

1. Đăng nhập Alibaba Cloud console theo RAM role được phép quản trị Security Center.
2. Vào **Security Center → System Configuration → Feature Settings → Agent**; chọn **Agent Not Installed** (tên mục có thể thay đổi).
3. Xác nhận server đúng tài khoản/vùng, đang **Running**, ở **VPC** và có **Cloud Assistant** hoạt động; xem region có hỗ trợ one-click hay không.
4. Chọn server và **Install Agent**; theo dõi task, không tự giả định thành công chỉ vì đã bấm.
5. Quay lại **Asset Center → Host → Server**; xác nhận trạng thái **Online**, nhóm máy, authorization và thời gian scan.
6. Ghi kết quả vào inventory/CMDB; thử một đợt security check được cấp phép trên **staging**.

**Nếu ECS không xuất hiện**, kiểm tra region selector, account, thời gian đồng bộ asset, trạng thái ECS và đã cài agent hay chưa. Có thể dùng **Sync Now** khi cần kiểm tra gấp; refresh chưa chắc giúp nếu đang chọn sai vùng.

### 5.3. General installation cần thực hiện có kiểm soát

Với server dùng phương án manual, tạo installation command trong console theo **OS, service provider, nhóm đích, access method và hạn sử dụng**, rồi chạy trên host bằng quyền được phê duyệt. Không dùng một lệnh giả định chung vì payload/token/endpoint phụ thuộc account.

**Các bước kiểm tra read-only trên Linux:**

```bash
# Xác định OS, kernel, quyền user và trạng thái host.
cat /etc/os-release
uname -r
id
date -u

# Xem sơ bộ tiến trình liên quan đến Security Center agent.
# Tên tiến trình có thể thay đổi theo phiên bản.
ps -ef | grep -E '[A]liYunDun|[A]liSecCheck|[A]liYunDunMonitor'

# Xem dung lượng filesystem của agent nếu đã cài.
df -h /usr/local/aegis
```

Không xem tiến trình `AliYunDun` như bằng chứng đủ mạnh: agent có thể chạy nhưng **Offline** trên console vì DNS/TLS/egress hoặc backend chưa nhận heartbeat. Kết quả cuối phải kiểm tra trong Security Center.

**Lưu ý custom image:** không clone một image đã khởi động/đăng ký agent đầy đủ sang nhiều ECS rồi giữ chung agent ID. Dùng quy trình **batch installation via custom image** trong hướng dẫn chính thức để mỗi instance tạo định danh riêng khi boot.

### 5.4. Quyền đặc biệt và xung đột

Agent có thể chạy bằng **root trên Linux / SYSTEM trên Windows** để theo dõi ở tầng OS. Đây là thành phần tin cậy có đặc quyền cao, nên:

- Cài từ nguồn chính thức và kiểm tra edition/OS/kernel plugin tương thích.
- Đảm bảo security agent khác không gây xung đột; kiểm tra hướng dẫn hỗ trợ trước khi thay đổi endpoint protection.
- Hạn chế ai được phép tắt, gỡ hoặc sửa cấu hình agent.
- Giám sát CPU/RAM của agent trong lúc full scan, nhất là ECS cấu hình nhỏ.
- Không tắt agent để khắc phục nhanh lỗi hiệu năng mà chưa đánh giá tác động và có kiểm soát bù trừ.

## 6. Quản lý lỗ hổng: từ phát hiện đến verify

### 6.1. Hiểu danh sách lỗ hổng

Trong Security Center, truy cập phần **Risk Governance → Vulnerability Management** hoặc mục tương ứng; chọn region/vùng tài sản. Các loại lỗ hổng có thể bao gồm:

- **Linux Software Vulnerabilities:** package OS và phần mềm liên quan tới distribution.
- **Windows System Vulnerabilities:** bản vá Windows và thành phần hỗ trợ.
- **Application / Urgent Vulnerabilities:** sản phẩm/application có lỗ hổng cần kiểm tra riêng.
- **Container Image Vulnerabilities:** image/layer/container khi tính năng được bật và cấp phép.

Một phát hiện cần gắn với **CVE/điểm yếu, phiên bản, máy bị ảnh hưởng, severity, tính phơi lộ, thời điểm scan, trạng thái remediation và owner**. Không kết luận một CVE vẫn khai thác được chỉ từ tên package nếu distribution có backport bản vá mà version string không hiển thị như upstream. Đối chiếu bản vá được nhà cung cấp OS công bố và kết quả verification.

### 6.2. Ưu tiên theo rủi ro thực tế

Ví dụ hai máy đều có một CVE nghiêm trọng:

- Máy A phục vụ API public, đang mở dịch vụ lỗi thời ra Internet, xử lý thông tin nhạy cảm.
- Máy B là instance staging cách ly mạng, chưa có dữ liệu thật, có kế hoạch xóa sau thử nghiệm.

Cùng CVSS không có nghĩa cùng mức khẩn cấp. Đánh giá theo:

```text
priority =
  exposure (Internet / VPC / private)
  + exploitability (public exploit / exploitation observed)
  + business impact (data / availability / criticality)
  + compensating controls (SG / WAF / network isolation)
  + patch feasibility and deadline
```

Đây là **khung tư duy**, không phải thuật toán cộng điểm chính thức của Security Center. Đề xuất SLA nội bộ, ví dụ **Critical khai thác được trên máy public: 24–48 giờ**, High khác: 7 ngày, Medium: 30 ngày. Chỉ là **ví dụ chính sách**, cần điều chỉnh với yêu cầu pháp lý, mức độ sự cố, khả năng rollback và rủi ro tương ứng.

### 6.3. Quy trình vá có kiểm soát

```mermaid
flowchart TD
    D["Vulnerability detected"] --> A["Xác minh asset / phiên bản / exposure"]
    A --> R["Đánh giá rủi ro và owner"]
    R --> T["Backup snapshot + kiểm thử staging"]
    T --> P{"Patch hỗ trợ và thành công?"}
    P -->|Có| V["Apply trong maintenance window"]
    P -->|Không| W["Manual fix / version upgrade / compensating control"]
    V --> H["Health check + business regression"]
    W --> H
    H --> C["Security Center Verify / rescan"]
    C --> E{"Còn rủi ro?"}
    E -->|Có| A
    E -->|Không| L["Đóng ticket và lưu evidence"]
```

1. **Xác nhận:** phiên bản OS/application, asset criticality, có bản vá tương thích không, có reboot/kernel upgrade hay không.
2. **Chuẩn bị:** snapshot ECS hoặc phương án backup được thử khôi phục, note điểm rollback, health check và tác động tới database/distributed workflow.
3. **Thử staging/canary:** cập nhật bằng công cụ package manager chuẩn của OS hoặc bản ứng dụng mới; chạy smoke/integration test.
4. **Thực hiện:** vá theo nhóm nhỏ, thực hiện trong maintenance window có owner và rollback plan; nếu ứng dụng chạy trên nhiều ECS sau SLB, drain traffic từng instance trước khi reboot nếu được thiết kế.
5. **Xác minh:** xem Security Center **Verify/rescan** để xác nhận trạng thái **Fixed**, đồng thời kiểm tra service health và business metrics.
6. **Báo cáo:** ghi ticket, version trước/sau, snapshot, thời điểm, bằng chứng lỗ hổng hết và rủi ro còn tồn đọng.

Security Center có **one-click fix/auto-fix** cho một số lỗ hổng và edition, nhưng **không phải mọi CVE đều hỗ trợ**, một số bản vá cần reboot và có thể gián đoạn dịch vụ. Tự động vá kernel/OS trong sản xuất khi chưa thử sẽ làm tăng rủi ro. Dùng console kiểm tra điều kiện và loại lỗ hổng, không nhấn fix hàng loạt chỉ để giảm số lượng cảnh báo.

**Trường hợp chưa vá được:** thực hiện giảm phơi lộ (chặn inbound không cần thiết, WAF/Cloud Firewall/SG, tắt dịch vụ không dùng), ghi risk acceptance có **người phê duyệt và hạn hết hiệu lực**. Risk acceptance không phải trạng thái *Fixed*.

## 7. Baseline Risk Check và CSPM

### 7.1. Baseline bảo mật máy chủ là gì?

**Baseline** là bộ chính sách cấu hình tối thiểu nên có với hệ điều hành, database/middleware hoặc container, ví dụ:

| Hạng mục | Câu hỏi kiểm tra | Hướng khắc phục có kiểm chứng |
| --- | --- | --- |
| SSH/RDP | Có mở remote login trực tiếp rộng ra Internet? Có tài khoản yếu? | Giới hạn Security Group, MFA/bastion khi phù hợp, quản lý key |
| Tài khoản hệ thống | Có user không dùng, tài khoản mặc định hoặc đặc quyền quá rộng? | Gỡ hoặc khóa theo quy trình, quyền sudo tối thiểu |
| Patch level | OS/agent runtime có nhận cập nhật bảo mật? | Patch theo lịch, lifecycle OS và image |
| Logging/audit | Có ghi và lưu log đăng nhập/thay đổi nhạy cảm? | auditd/journald/SLS hoặc hệ thống log được chấp thuận |
| Firewall | Có cổng không cần thiết mở trên host/security group? | Allowlist theo ứng dụng, xác minh luồng thật |
| File/secret permissions | File chứa credential có quyền rộng? | Quyền filesystem tối thiểu, secret manager |
| Middleware | Database/cache mở public hoặc không xác thực? | VPC private, auth/TLS, allowlist và rotation |
| Backup/recovery | Có snapshot/backup và thử restore? | Lịch backup, retention và test khôi phục |

Security Center **Baseline Risk Check** có thể quét weak password, system/middleware configurations hoặc container rules tùy edition. Trên console mới, nó nằm trong khu vực **Risk Governance → CSPM → Baseline Risk**. Rule không áp dụng cho một OS cụ thể phải được phân loại **not applicable**, không ép toàn bộ server theo cùng một benchmark.

**Ví dụ:** lệnh đọc trạng thái dịch vụ lắng nghe trên Linux staging:

```bash
# Chỉ quan sát, không đổi cấu hình bảo mật.
ss -lntup
grep -E '^PRETTY_NAME=' /etc/os-release
timedatectl status

# Xem chính sách sshd hiệu lực (cần quyền đọc cấu hình).
# Thay vì sửa trực tiếp, lập change request theo baseline đã duyệt.
sudo sshd -T | grep -E '^(permitrootlogin|passwordauthentication|pubkeyauthentication) '
```

`ss` không thay thế quét bên ngoài Security Group/NAT; cấu hình SSH hiệu lực còn chịu các `Match` block hoặc điều kiện user/source, vì vậy kết quả tổng quát cần được xem cùng cấu hình thực tế. Chỉ dùng lệnh `sshd -T` nếu máy có SSH server và người chạy được cấp phép; không tự đổi `PasswordAuthentication` trên máy chưa xác minh có lối truy cập khác, vì có thể khóa đội vận hành khỏi host.

### 7.2. CSPM kiểm tra ở lớp cloud

Trong khi baseline xem **bên trong OS**, **Cloud Security Posture Management** có thể phát hiện **cloud resource misconfigurations** như:

- Security Group quá rộng trên port quản trị.
- RAM user/role có quyền vượt nhu cầu, AccessKey không quản lý/rotation phù hợp.
- OSS bucket sai chính sách public access hoặc chưa bật kiểm soát dữ liệu.
- RDS expose hoặc thiếu backup/audit theo chuẩn của nhóm.
- Cloud logs/audit/monitoring chưa bật cho tài nguyên quan trọng.
- Attack path giữa identity, resource exposure và dữ liệu nhạy cảm khi tính năng đó được cấp phép.

Để đọc cấu hình cloud, CSPM có thể cần **service-linked role** (ví dụ `AliyunServiceRoleForSasCspm`) và cấp quyền tài khoản. Xác nhận quyền trước khi ủy quyền; mỗi action tự sửa phải được review, vì CSPM có thể đưa ra phương án nhưng không hiểu toàn bộ phụ thuộc nghiệp vụ.

### 7.3. Vòng đời baseline

1. Chọn benchmark/chuẩn cho từng nhóm OS và ứng dụng, xác định check items phù hợp với edition.
2. Chạy kiểm tra ở **staging** và chọn máy canary.
3. Đánh giá mỗi finding: rủi ro thật, false positive, not applicable hay exception có hạn.
4. Tạo thay đổi qua IaC, configuration management hoặc AMI/custom image để lần tạo ECS sau dùng baseline mới.
5. Scan lại và ghi **bằng chứng cấu hình đã sửa**.
6. Quét định kỳ, theo dõi drift; nếu một nhóm server tái phát finding, điều tra quy trình tạo image/deployment.

Một thay đổi cấu hình được đánh dấu thành công trong UI **không có nghĩa** đã kiểm tra ứng dụng chạy tốt. Luôn đối chiếu SSH access, agent status, network, Java health endpoint và test kinh doanh.

## 8. Phát hiện và xử lý cảnh báo xâm nhập

### 8.1. Alert không đồng nghĩa sự cố đã xác nhận

**Detection and Response → Alerts** hiển thị alert liên quan tới host (CWPP) và các loại tài sản khác tùy edition/Agentic SOC. Ví dụ:

| Cảnh báo | Giả thuyết cần kiểm tra | Hành động điều tra ban đầu |
| --- | --- | --- |
| Login từ vị trí/IP bất thường | Tài khoản bị lộ, hoặc admin làm việc từ VPN mới | Đối chiếu lịch change, user, IP, MFA, login log |
| Brute-force / login thành công sau nhiều lần thử | Có thể bị dò mật khẩu | Kiểm tra SSH/RDP, Security Group, account, session |
| Crypto miner hoặc malware | CPU bị chiếm dụng, process bất thường | Thu evidence process, binary, network và CPU |
| Web shell | File đáng ngờ trong webroot/deployment | Kiểm tra hash, source release, upload path, quyền file |
| Reverse shell / command execution bất thường | Khả năng RCE hoặc tool vận hành hợp lệ | Xem process tree, parent, connection và audit events |
| Agent offline bất thường | Agent bị chặn hoặc không kết nối backend | Kiểm tra process, network, policy và thời điểm |
| Cloud credential anomaly | AccessKey/RAM bị dùng bất thường | Tra ActionTrail/API calls, credential owner và ảnh hưởng |

**Không tự động xóa file hoặc terminate process trong lúc chưa đánh giá.** Cần bảo toàn bằng chứng điều tra, tránh làm mất dữ liệu quan trọng hoặc dừng service hợp lệ. Với dấu hiệu xâm nhập đang hoạt động, áp dụng kế hoạch ứng cứu của tổ chức: điều phối owner, security, SRE, hạn chế kết nối ở mức cần thiết, bảo vệ dữ liệu và quyết định cô lập host theo mức độ nghiêm trọng.

### 8.2. Quy trình xử lý alert

```mermaid
flowchart TD
    A["Security Center alert"] --> B["Xác nhận tài sản và severity"]
    B --> C["Tập hợp bằng chứng: thời gian, process tree, IP, file, log"]
    C --> D{"True positive?"}
    D -->|Chưa rõ| E["Phân tích thêm và đối chiếu release/change"]
    E --> D
    D -->|Có| F["Containment có phê duyệt"]
    F --> G["Eradication và sửa root cause"]
    G --> H["Quét lại, kiểm tra monitor, restore service"]
    H --> I["Đóng ticket + lessons learned"]
    D -->|False positive có chứng cứ| J["Ignore theo lần hoặc exception có phạm vi/hạn"]
    J --> K["Review suppression rule và monitor tái diễn"]
```

Trên Security Center, **Ignore** chỉ đánh dấu sự kiện hiện tại, không tự sửa nguyên nhân. **Add to Whitelist** có thể khiến cảnh báo tương tự trong tương lai không được thông báo, nên cần phạm vi hẹp, điều kiện chính xác, thời hạn review và ghi risk owner. Không whitelist toàn bộ host/cluster chỉ vì một tiến trình kiểm thử có cảnh báo.

Các hành động như **quarantine file, block IP, terminate process, virus cleanup** có thể cần edition/authorization; đồng thời có thể ảnh hưởng nghiệp vụ. Chỉ áp dụng sau khi xác minh đối tượng và dự kiến tác động, trừ trường hợp playbook ứng cứu đã được phê duyệt trước.

### 8.3. Ví dụ điều tra read-only trên ECS Linux

Giả định alert nói tiến trình Java bất thường gọi một shell. Đội vận hành không cần chạy script lạ để điều tra:

```bash
# Thời gian và snapshot hệ thống:
date -u
uptime
ps -eo pid,ppid,user,etime,%cpu,%mem,args --sort=-%cpu | head -n 25

# Liệt kê port đang mở, không thay đổi firewall:
ss -lntup

# Với systemd-based host: xem sự kiện service theo khoảng thời gian.
journalctl --since "30 minutes ago" -p warning --no-pager
```

Đối chiếu với process tree/command line trong alert, image digest hoặc package deployment, log audit và lịch CI/CD. Không upload raw process environment hoặc log có secret vào ticket mở rộng. Khi nghi compromise, không tin tuyệt đối vào dữ liệu ghi trên host; cần đối chiếu telemetry bên ngoài, snapshot/evidence theo quy trình IR.

## 9. Giám sát, thông báo và tích hợp vận hành

### 9.1. Các lớp cảnh báo

Một chính sách thực tế nên có hai tầng:

**Tầng detection:** Security Center sinh alert khi agent hoặc dịch vụ phát hiện vấn đề, ví dụ Critical/High host alert, malware, brute-force, CSPM configuration drift, lỗ hổng mới.

**Tầng operational:** một hệ thống monitoring khác (CloudMonitor/SLS/ARMS hoặc monitoring nội bộ) theo dõi **coverage và độ tin cậy của việc phát hiện**, ví dụ 5 ECS đang chạy nhưng agent offline, scan không chạy theo lịch, backlog ticket Critical hoặc máy mới chưa được cấp bảo vệ.

Nếu agent offline, không có alert mới chưa chắc là dấu hiệu an toàn; có thể do **mất khả năng quan sát**.

### 9.2. Cấu hình Notification Settings

Trong Security Center, vào **System Configuration / System Settings → Notification Settings**, chọn vùng tài sản và:

1. Chọn loại event (security alerts, vulnerabilities, baseline risk, agent issue nếu có).
2. Chọn mức quan tâm **Critical/High/Medium/Low** và lịch nhận (24 giờ hoặc giờ làm việc).
3. Chọn kênh được hỗ trợ: email, internal message, DingTalk robot hoặc tích hợp CloudMonitor tùy tính năng.
4. Đặt owner/on-call; bảo vệ webhook URL như secret.
5. Kiểm tra notification bằng một cảnh báo thử được phép hoặc chức năng Test của console, không tạo malware thật trên production.
6. Ghi runbook, thời hạn escalation, người chịu trách nhiệm và cách xử lý false positives.

Không áp dụng cùng một policy thông báo cho mọi event. Tình huống phát hiện miner hoặc successful brute-force có thể cần on-call ngay, trong khi baseline mật khẩu yếu trên host staging có thể quản lý qua ticket theo SLA. Nhưng các sự kiện quan trọng liên quan dữ liệu cá nhân có thể đòi báo cáo pháp lý riêng.

### 9.3. Liên kết với hệ sinh thái Alibaba Cloud

| Thành phần | Dữ liệu giúp trả lời | Công việc thực tế |
| --- | --- | --- |
| **Security Center** | Agent coverage, vulnerability, baseline, alert, score | Detect, triage, verify |
| **ECS/SLB/Auto Scaling** | Instance lifecycle, rollout, server availability | Xác định máy bị ảnh hưởng và giảm traffic khi sửa |
| **RAM/ActionTrail** | Identity, thay đổi quyền và API activity | Điều tra token/AccessKey bất thường |
| **VPC/Security Group/Cloud Firewall** | Network exposure, reachability | Giảm attack surface, containment theo playbook |
| **OSS/RDS** | Cấu hình storage/database, backup/audit | Xác minh CSPM finding |
| **SLS** | Log ứng dụng/OS, correlation ID | Tìm dấu hiệu trước/sau sự cố và giữ audit logs |
| **CloudMonitor/ARMS** | CPU, memory, availability, latency | Phát hiện tác động nghiệp vụ và thay đổi hiệu năng sau patch |
| **ACK/ACR** | Node, image, container và cluster posture | Kiểm tra layer host/container phù hợp edition |

Trong incident, gom **timeline chuẩn UTC**: thời điểm alert, máy/tài khoản, log/trace, scan, patch/reboot, trạng thái agent và health API. Lưu dữ liệu nhạy cảm ở kho hạn chế quyền.

## 10. Xây chỉ số đo posture có ý nghĩa

Một **security score** tốt cần bổ sung KPI để phản ánh mức độ bao phủ và rủi ro tồn đọng, đặc biệt khi có Auto Scaling.

| KPI | Cách đo | Vì sao cần |
| --- | --- | --- |
| **Agent coverage** | Host đang chạy có agent Online / tổng host đang chạy thuộc scope | Nhìn thấy lỗ hổng quan sát |
| **Authorized coverage** | Host Online với edition/level đáp ứng chuẩn / tổng host thuộc scope | Tránh nhầm agent Online với đủ chức năng |
| **High/Critical unpatched** | Số finding mức cao chưa sửa, nhóm theo exposed/criticality | Theo dõi backlog ưu tiên |
| **Mean/median time to remediate** | Thời gian từ finding đến verify Fixed | Đo tốc độ sửa và xác minh |
| **SLA compliance** | Finding đóng trước deadline / tổng finding có hạn SLA | Đo thực thi thay vì số lần scan |
| **Baseline compliance** | Check passed / applicable checks trên nhóm asset | Theo dõi hardening và drift |
| **Agent offline duration** | Tổng thời gian offline của host quan trọng | Bảo vệ khả năng quan sát |
| **Alert triage latency** | Thời gian nhận đến khi xác nhận true/false positive | Đánh giá ứng trực |
| **Suppression/exception age** | Tuổi và ngày hết hạn của ignore/whitelist | Giảm rủi ro che mất alert mới |
| **Post-patch regression** | Sự cố/reboot không thành công sau change | Cân bằng bảo mật với availability |

### 10.1. Ví dụ tính coverage có denominator đúng

Giả sử inventory có **120 ECS đang Running** trong scope; 105 máy agent Online, 9 Offline, 6 chưa cài. Trong số 105 Online, chỉ **96** có authorization/level đáp ứng baseline nội bộ:

```text
agent_coverage = 105 / 120 * 100 = 87.5%
authorized_coverage = 96 / 120 * 100 = 80.0%

critical_visibility_gap = 120 - 105 = 15 hosts
protection_entitlement_gap = 105 - 96 = 9 hosts
```

Không báo “100% protected” chỉ vì 100% số **máy xuất hiện trong danh sách đã bảo vệ** đang Online. Phải đối chiếu với ECS inventory thực tế, tài khoản khác, ASG và host mới chưa đồng bộ.

### 10.2. Bảng theo dõi risk register tối thiểu

```text
finding_id | asset_id | environment | severity | exposure | business_owner
detected_at | remediation_owner | target_due | action_plan | exception_until
current_status | last_verify_at | evidence_link | change_ticket
```

Không đưa secrets vào risk register. Với một finding trên nhiều host, ghi riêng từng asset và phiên bản vì trạng thái sửa khác nhau. Tạo view theo team/region và hiển thị ngày hết SLA cho các finding mở.

## 11. Chi phí, hiệu năng và khả năng mở rộng

### 11.1. Dự trù chi phí Security Center

Chi phí có thể đến từ **edition subscription theo tài sản/khả năng**, **pay-as-you-go**, add-ons như CSPM, anti-ransomware, Agentic SOC, vulnerability fixing, lưu log và burst protection. Giá thay đổi theo region/gói/thời hạn, vì vậy không ghi một giá USD/host cố định vào bài học.

Lập bảng dự toán:

| Đầu vào | Ví dụ cần đo | Tác động |
| --- | --- | --- |
| Số host bảo vệ | ECS luôn chạy + đỉnh Auto Scaling | Authorization/instance billing |
| Loại host | Linux/Windows, ECS/container node/other | Feature compatibility và khác biệt coverage |
| Protection level | Mức cần cho malware/vulnerability/baseline/containers | Chọn edition hoặc PAYG phù hợp |
| Số lần chạy scan | Quét nhanh/đầy đủ, baseline, lịch tự động | Tài nguyên agent, quota/add-on |
| Số alert/log, thời gian lưu | Data volume và retention | Chi phí tính năng bổ sung/SLS |
| Region/network | Vùng máy và endpoint agent | Network/proxy, residency và vận hành |

Nếu dùng hybrid billing, host tăng vượt quota subscription có thể tiêu thụ pay-as-you-go theo chính sách hiện hành. Đặt billing alert, báo cáo usage theo ngày và cập nhật định mức khi ASG thay đổi.

### 11.2. Hiệu năng agent và scan

Agent thường nhẹ khi chạy nền nhưng các tác vụ **full scan, vulnerability discovery, malware detection** có thể tăng CPU, RAM và I/O trong thời gian thực hiện. Lập lịch:

- Chạy scan nặng trên staging trước, đo CPU, disk latency và application p95.
- Chia batch cho nhiều ECS quan trọng thay vì quét đồng loạt.
- Kiểm tra compatibility với third-party antivirus/EDR trước khi cài.
- Với ECS nhỏ, ưu tiên giảm tần suất tác vụ nặng và phân lịch phù hợp thay vì tắt agent hoàn toàn.
- Khi phát hiện agent ảnh hưởng hiệu năng, dùng **Agent Troubleshooting** và log phù hợp, lập incident/ticket; không chỉnh tiến trình agent bằng lệnh kill thiếu hướng dẫn.

## 12. Lỗi thường gặp và runbook xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách kiểm tra |
| --- | --- | --- |
| ECS không xuất hiện ở Asset Center | Sai region/vùng tài sản, chưa đồng bộ, khác account | Chọn Chinese Mainland/Outside, sync và đối chiếu ECS |
| Agent đã cài nhưng **Offline** | DNS/egress/TLS, process bị dừng, server tắt hoặc proxy lỗi | Agent Diagnostics, process, network, heartbeat; không phỏng đoán |
| **Unprotected** hoặc **Unauthorized** | Agent tạm dừng/thiếu hoặc authorization không đủ | Xem riêng Agent status và Protection level/edition |
| Cài agent bằng script thất bại | Key hết hạn, OS không hỗ trợ, thiếu quyền root/admin, kết nối lỗi | Tạo lại từ console, check OS, firewall outbound |
| Clone ECS image, máy mới không report | Trùng agent ID do tạo image sau khi agent đăng ký sai quy trình | Dùng quy trình batch image chính thức |
| Không thấy baseline check | Edition hoặc CSPM chưa bật, policy chưa áp vào máy | Kiểm tra entitlement, rule/scope, agent |
| Security Score tăng nhưng CVE chưa vá | Ignore/whitelist hoặc weighting thay đổi | Đối chiếu risk register và verify thực |
| One-click fix không hiện | Loại vuln/OS/edition không hỗ trợ | Đọc remediation guidance và manual fix |
| Vá xong nhưng UI vẫn Unfixed | Chưa Verify, chưa rescan, metadata chưa đồng bộ | Kích hoạt Verify và xác minh OS/app |
| Lỗi ứng dụng sau hardening SSH/firewall | Chặn luồng hoặc tài khoản service thật | Rollback theo change plan, test business flow |
| Alert mining tái xuất hiện | Persistence, cron, backdoor hoặc lateral movement | Điều tra process tree, login, network và root cause |
| False positive bị lặp | Chỉ Ignore current event | Nếu thật sự false positive, dùng rule có scope/hạn rõ |
| Không nhận thông báo | Sai notification item, severity, lịch, người nhận, region | Kiểm tra Notification Settings và contact |
| Chi phí tăng sau scale-out | Host entitlement/burst usage/add-on | Kiểm tra số host đang bảo vệ, billing/quota |

### 12.1. Runbook: agent Offline trên ECS production

1. Xác định **instance ID, region, owner, lần cuối Online, trạng thái Running và loại máy**.
2. Xem Security Center **Agent Troubleshooting/Diagnostics** và thời điểm heartbeat cuối.
3. Kiểm tra host còn hoạt động: CPU, disk, clock, process liên quan, các thay đổi agent/OS trong thời gian gần đây.
4. Kiểm tra tuyến outbound **chỉ đến endpoint chính thức** cần thiết, DNS, proxy, TLS và Security Group/NACL nếu áp dụng. Không mở inbound rộng để chữa lỗi outbound.
5. Khởi phục theo hướng dẫn agent **đúng phiên bản** hoặc cài lại khi có chỉ dẫn; không clone hay xóa thủ công folder agent khi chưa có quy trình.
6. Xác nhận **Online + authorization + lần quét/alert mới** và ghi downtime không có telemetry.

### 12.2. Runbook: phát hiện Critical CVE trên host public

1. Xác định asset owner, gói bị ảnh hưởng, phiên bản, public exposure và advisory; xác minh CVE có áp dụng thực tế.
2. Đặt mức khẩn cấp và remediation deadline theo risk, chuyển alert/ticket cho owner; đánh giá cần hạn chế inbound trước hay không.
3. Tạo snapshot/backup và kiểm thử trên canary. Nếu có SLB/ASG, lên kế hoạch drain/replace instance phù hợp.
4. Vá từng đợt nhỏ, reboot nếu bản vá cần, kiểm tra Java service health, traffic và metric.
5. Security Center **Verify** hoặc quét lại; chỉ đóng ticket khi chứng cứ cho thấy vấn đề không còn, lưu change ID và kết quả.
6. Nếu chưa vá được, áp dụng compensating controls và exception có thời hạn, tránh đánh dấu Fixed giả tạo.

### 12.3. Runbook: cảnh báo login bất thường

1. Xác minh username/host/time/source IP và change window; đối chiếu IAM, VPN/bastion và log SSH/RDP.
2. Nếu nghi credential bị lộ, thực hiện quy trình IR: hạn chế phiên, rotate khóa/password, rà soát quyền và dấu vết truy cập theo phê duyệt.
3. Kiểm tra các hoạt động sau đăng nhập: user creation, sudo, file changes, network connection, cron, AccessKey usage.
4. Đánh giá lateral movement tới ECS khác trong cùng VPC và bảo vệ bằng network/identity controls cần thiết.
5. Thu bằng chứng, xử lý root cause, theo dõi alert tái xuất hiện và cập nhật playbook.

## 13. Bài thực hành có tiêu chí nghiệm thu

**Bối cảnh:** dựng một ECS Linux trong VPC staging để chạy API Java đơn giản. Tạo Security Group chỉ cho phép đúng nguồn quản trị và cổng ứng dụng cần thiết. Nếu có ACK, phân biệt host security trên ECS node và container/K8s security bằng so sánh chức năng trong edition. Không sử dụng môi trường production để cố ý tạo malware hoặc cố tình mở cổng nhạy cảm ra Internet.

### Phần A — inventory và agent

1. Kiểm kê ECS trong một region, ghi owner/group/OS/Internet exposure/edition.
2. Kiểm tra agent; nếu chưa cài, dùng one-click hoặc install command chính thức trên staging được ủy quyền.
3. Xác minh Online trên Asset Center và trạng thái authorized; ghi thời gian đồng bộ.
4. Lập báo cáo coverage gồm **denominator tất cả máy Running** trong scope.

### Phần B — vulnerability và baseline

1. Bật chức năng scan tương ứng edition; lấy một danh sách finding thật trên staging (nếu không có finding, dùng dữ liệu mẫu **được gắn nhãn mô phỏng**).
2. Với mỗi finding, phân tích CVE/rule, khả năng phơi lộ, rủi ro nghiệp vụ, owner và khuyến nghị.
3. Chọn một vấn đề cấu hình **an toàn để thử trong staging**, ví dụ quyền file log/test account không phù hợp hoặc package cần update.
4. Sao lưu/snapshot, sửa qua change plan, test ứng dụng và chạy Verify/rescan.
5. Lưu evidence trước/sau và báo cáo kết quả, kể cả khi scan không hỗ trợ auto-fix.

### Phần C — tình huống cảnh báo

1. Đọc một **alert thật đã được phép truy cập** hoặc bản mô phỏng về đăng nhập bất thường, mô tả time/asset/user/source IP và mức nguy cơ.
2. Phân tích true positive/false positive bằng log và lịch thay đổi; không dùng chức năng quarantine/kill process ngoài môi trường được phê duyệt.
3. Viết playbook containment/eradication/verification, và nêu rõ khi nào dùng Ignore, khi nào dùng Whitelist.

### Phần D — vận hành và báo cáo

1. Tính coverage, số Critical/High mở, baseline compliance và thời gian quét.
2. Tạo lịch quét phù hợp với CPU/IO ECS và maintenance window.
3. Thiết lập người nhận notification Critical/High, thử bằng chức năng test của console nếu được hỗ trợ.
4. Lập bảng dự kiến chi phí theo số ECS hiện tại và tăng trưởng ASG; xác định add-on không dùng tới.
5. Đánh giá cấu hình mạng và tài khoản RAM song song với Security Center, ghi các khoảng trống ngoài phạm vi agent.

**Tiêu chí đạt:** có inventory host và coverage hợp lệ; chứng minh ít nhất một ECS staging có agent Online/đúng authorization; hiểu khác biệt giữa vulnerability, baseline và CSPM; có ticket remediation với backup/test/Verify; giải thích một alert theo evidence; xác định được trường hợp agent offline và rủi ro whitelist; có phương án duy trì security posture khi ECS scale hoặc thay máy.

Nếu chưa có tài khoản Alibaba Cloud hoặc tính năng edition chưa được mua, có thể hoàn thành **phần mô hình/risk register và data giả lập**; không báo đã chạy scan hoặc khắc phục trên Security Center khi chưa có kết quả từ console.

## 14. Câu hỏi ôn tập và tình huống mở rộng

1. Tại sao 100 ECS đã hiển thị trong Asset Center chưa đủ để kết luận 100% được bảo vệ?
2. Agent Online nhưng server chỉ có Basic/Unprotected entitlement thì có thể bỏ qua lỗ hổng gì?
3. Một CVE Critical trên máy private và CVE High có exploit công khai trên API public cần xử lý ra sao?
4. Vì sao phải làm snapshot, kiểm thử staging và Verify lại sau one-click fix?
5. Sự khác nhau giữa **Baseline Risk Check** (OS/middleware) và **CSPM cloud product configuration** là gì?
6. Khi một alert bị Ignore, liệu mã độc đã được xóa chưa? Những hệ quả của whitelist rộng là gì?
7. Làm thế nào để biết security posture thực sự cải thiện khi Security Score tăng?
8. Auto Scaling tăng từ 20 lên 80 ECS sẽ ảnh hưởng thế nào đến agent coverage, authorization và chi phí?
9. Khi phát hiện host miner, những bằng chứng nào cần lưu trước khi quyết định cô lập?
10. Kiểm tra Security Center nên kết hợp thế nào với RAM, VPC, CloudMonitor, SLS và backup để tránh blind spots?

## Tài liệu tham khảo chính thức

- [Security Center — Features](https://www.alibabacloud.com/help/en/security-center/functions-and-features) — phân biệt edition, agent, host/container security, baseline và CSPM.
- [Security Center — Security posture overview](https://www.alibabacloud.com/help/en/security-center/user-guide/security-overview) — Security Score và xu hướng rủi ro.
- [Security Center — Manage servers](https://www.alibabacloud.com/help/en/security-center/manage-servers) — Asset Center, nhóm tài sản, trạng thái agent/protection.
- [Security Center — Install the agent](https://www.alibabacloud.com/help/en/security-center/install-the-security-center-agent) — one-click, general installation, custom image, troubleshooting.
- [Security Center — Supported systems](https://www.alibabacloud.com/help/en/security-center/overview-of-the-security-center-agent) — OS/kernel và plugin được hỗ trợ.
- [Security Center — Manage vulnerabilities](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-vulnerabilities) — phát hiện, fix, verify và xuất danh sách.
- [Security Center — Baseline risk check](https://www.alibabacloud.com/help/en/security-center/user-guide/baseline-check) — check items, policy và mức tính năng.
- [Security Center — CSPM overview](https://www.alibabacloud.com/help/en/security-center/user-guide/cspm) — cấu hình cloud product, baseline và attack path.
- [Security Center — Analyze and handle alerts](https://www.alibabacloud.com/help/en/security-center/user-guide/view-and-handle-alert-events) — triage, Ignore/Whitelist và xử lý.
- [Security Center — Notification settings](https://www.alibabacloud.com/help/en/security-center/use-the-notification-feature) — nhận cảnh báo theo loại, mức độ và kênh.
- [Security Center — Billing description](https://www.alibabacloud.com/help/en/security-center/billing-overview) — subscription, pay-as-you-go và add-ons.
- [ECS — Enable host security](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-host-security) — quy trình bật bảo vệ host ECS.

*Tài liệu được biên soạn với nguồn Alibaba Cloud được kiểm tra đến ngày **29/11/2026**. Trước khi thực hành trong production, xác nhận phiên bản console, region, edition, loại server, chi phí hiện hành và các bước kiểm tra tương ứng. Nội dung bước viết tài liệu chưa thay thế vòng đánh giá học thuật/Content QA ở bước sau.*

