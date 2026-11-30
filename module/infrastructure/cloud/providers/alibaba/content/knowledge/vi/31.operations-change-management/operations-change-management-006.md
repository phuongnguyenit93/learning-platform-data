# Tự động hóa vá lỗi và kiểm tra sau bảo trì trên Alibaba Cloud

## 1. Mục tiêu và bối cảnh

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud với VPC, ECS, OSS, cơ sở dữ liệu, container, serverless, bảo mật, giám sát và kiểm soát chi phí. Bài thuộc chương **Vận hành và quản lý thay đổi**, tập trung vào việc **tự động hóa vá lỗi** và chứng minh rằng ứng dụng vẫn hoạt động sau bảo trì.

Sau bài học, người học có thể:

1. Phân biệt quét bản vá, cài bản vá, reboot, hậu kiểm và đóng một thay đổi đã phê duyệt.
2. Thiết kế một đợt bảo trì ECS có kiểm kê, baseline, canary, giới hạn số máy chạy đồng thời, dừng khi lỗi và phương án phục hồi.
3. Kết hợp **CloudOps Orchestration Service (OOS)** và **ECS Cloud Assistant** để thực thi và theo dõi công việc.
4. Viết lệnh kiểm tra an toàn cho ECS Linux và Windows, đánh giá trạng thái máy, kernel, dịch vụ và kết nối ứng dụng.
5. Dùng **ALB/SLB, CloudMonitor, SLS và ActionTrail** để xác minh sức khỏe dịch vụ và lưu bằng chứng.
6. Phân biệt việc vá OS của ECS với bảo trì ACK, RDS và SAE; xác định lớp hạ tầng mà người dùng được phép quản lý.
7. Thực hiện bài lab canary hai ECS và nghiệm thu bằng kết quả có thể truy vết.

**Nguyên tắc trung tâm:** một lệnh cập nhật package kết thúc với exit code 0 chưa chứng minh hệ thống đã bảo trì thành công. Cần kiểm tra phiên bản đã chạy, yêu cầu reboot, trạng thái dịch vụ, traffic thực tế và SLO.

## 2. Vì sao quản lý thay đổi quan trọng?

Giả sử ứng dụng Spring Boot `orders-api` đang chạy trên hai ECS phía sau Application Load Balancer (ALB). Bản vá kernel yêu cầu khởi động lại máy. Nếu chạy cập nhật và reboot đồng thời trên cả hai ECS, hệ thống có thể mất toàn bộ backend. Nếu cập nhật máy thứ nhất thành công nhưng chưa kiểm tra readiness mà đã chuyển sang máy thứ hai, các request vẫn có thể thất bại.

Một lần bảo trì đáng tin cậy phải trả lời được:

- **Vá gì?** Những gói hoặc lỗ hổng nào nằm trong baseline đã được duyệt?
- **Vá ở đâu?** Account, region, resource group, instance IDs và môi trường nào?
- **Khi nào?** Cửa sổ bảo trì, thời gian dự kiến, giới hạn gián đoạn?
- **Ai chịu trách nhiệm?** Owner, người phê duyệt, đội trực sự cố?
- **Có thể phục hồi không?** Snapshot, image, backup, kế hoạch failover hoặc dựng lại?
- **Đạt chưa?** Compliance, phiên bản kernel, readiness, giao dịch thử và metrics của dịch vụ.

| Khái niệm | Ý nghĩa |
| --- | --- |
| Patch inventory | Danh sách instance, OS, gói, phiên bản và quan hệ ứng dụng |
| Patch baseline | Quy tắc chọn những bản vá được phép áp dụng |
| Patch scan | Kiểm tra bản vá còn thiếu; thường không cài gì |
| Patch install | Thực hiện cập nhật các gói thuộc baseline |
| Maintenance window | Khoảng thời gian được duyệt, có người giám sát |
| Canary | Một hoặc vài máy đại diện được bảo trì trước |
| Batch / wave | Tập host được bảo trì trong một đợt |
| Post-maintenance verification | Kiểm tra OS, ứng dụng, traffic và tác động nghiệp vụ |
| Rollback / recovery | Phục hồi trạng thái phục vụ hoặc tiến hành sửa tiếp có kiểm soát |
| Evidence | Dấu vết execution, danh sách gói, metrics, phê duyệt và kết luận |

Cập nhật kernel có thể làm gói mới xuất hiện trên disk trong khi hệ thống vẫn đang chạy kernel cũ cho tới khi reboot. Một số bản vá không yêu cầu reboot nhưng dịch vụ phải restart để nạp thư viện mới. Do đó quy trình cần gắn quyết định reboot với tài liệu của bản vá và kiểm tra runtime.

## 3. Kiến trúc tự động hóa trên Alibaba Cloud

**CloudOps Orchestration Service (OOS)** điều phối workflow và lịch chạy; **Cloud Assistant** thực thi lệnh trong ECS qua agent mà không cần mở SSH trực tiếp. **RAM** hạn chế quyền điều phối và quyền API. **CloudMonitor** cung cấp metrics/alarms; **SLS** tập trung log; **ActionTrail** hỗ trợ truy vết thao tác qua API/console.

~~~mermaid
flowchart TD
    A["Change ticket và phê duyệt"] --> B["OOS: danh sách ECS, baseline, schedule"]
    B --> C["Preflight: scope, health, backup"]
    C --> D["Canary / Batch 1"]
    D --> E["Cloud Assistant: scan, patch, reboot khi cần"]
    E --> F["Hậu kiểm host, ứng dụng, ALB"]
    F --> G{"Health và SLO đạt?"}
    G -->|Có| H["Batch tiếp theo"]
    G -->|Không| I["STOP: cảnh báo và phục hồi"]
    H --> J["Đối chiếu compliance, kết thúc"]
    J --> K["Evidence: OOS, SLS, CloudMonitor, ActionTrail"]
~~~

### 3.1. Vai trò từng dịch vụ

| Dịch vụ | Dùng để làm gì | Giới hạn cần nhớ |
| --- | --- | --- |
| ECS | Máy chủ đích cần vá và reboot | Có thể chứa stateful data hoặc service quan trọng |
| OOS | Template, execution, lịch và điều kiện workflow; Patch Manager nếu OS và cấu hình hỗ trợ | Cần xác minh template/action và OS được hỗ trợ theo phiên bản |
| Cloud Assistant | Gửi lệnh Shell/PowerShell, thu kết quả, exit code và trạng thái invocation | Agent phải hoạt động; API nhận lệnh chưa có nghĩa lệnh đã chạy xong |
| ECS Snapshot / Image | Tạo recovery point hoặc mẫu host tốt | Snapshot không tự bảo đảm nhất quán ứng dụng |
| ALB/SLB | Ngừng nhận request mới, drain, health và đưa backend vào traffic | Cần đủ backend khác để tiếp nhận tải |
| CloudMonitor | CPU, disk, alarms, quan sát sau bảo trì | Host metrics chưa chứng minh nghiệp vụ thành công |
| SLS | Ứng dụng, hệ thống và error logs | Phải tránh ghi bí mật vào log |
| ActionTrail | Ai gọi API tạo/chạy lệnh, reboot, thay cấu hình | Không thay thế stdout của Cloud Assistant |
| RAM | Role chạy OOS và policy giới hạn target | Quyền RAM không thay quyền root trong OS |

Tên màn hình OOS, schema template và khả năng của Patch Manager có thể khác nhau theo region, loại ECS và OS. Đọc đúng danh sách hỗ trợ trước khi lập lịch rộng.

### 3.2. Hai hướng triển khai thực tế

**Dùng Patch Manager/khả năng dựng sẵn của OOS:** khi OS được hỗ trợ, chọn nhóm instance, baseline, chế độ scan/install và lịch. Kiểm tra cách tính compliance và hành vi reboot của cấu hình cụ thể.

**Dùng custom OOS orchestration:** tạo workflow gồm preflight, snapshot, drain, gọi Cloud Assistant cài bản vá, reboot có điều kiện, chờ máy/agent trở lại, hậu kiểm và stop-on-failure. Thích hợp nếu cần kiểm tra đặc thù của `orders-api` và cổng quyết định theo metrics.

API `RunCommand` hoặc `InvokeCommand` có thể tạo invocation bất đồng bộ; phải truy xuất kết quả cuối, mã thoát và timeout của từng instance. Không kết luận thành công chỉ từ HTTP 200 của lời gọi API.

## 4. Chọn phạm vi và giảm mức độ tác động

### 4.1. Inventory là điều kiện tiên quyết

Ví dụ danh sách trước khi vá:

| Instance | Môi trường | OS | Vai trò | AZ | Cách kiểm tra |
| --- | --- | --- | --- | --- | --- |
| `i-lab-dev-01` | dev | Alibaba Cloud Linux 3 | orders-api | A | systemd + HTTP readiness |
| `i-lab-stg-01` | staging | Ubuntu | orders-api | B | application smoke test |
| `i-prod-app-a` | prod | Alibaba Cloud Linux | orders-api | A | ALB + SLO |
| `i-prod-app-b` | prod | Alibaba Cloud Linux | orders-api | B | ALB + SLO |
| `i-prod-db-local` | prod | Windows/Linux | DB tự quản | A | Backup nhất quán + replication |

Các ID chỉ là minh họa. Đừng chọn chung tất cả instance dựa vào một tag mơ hồ như `Team=App`; đối chiếu account, region, ID, tag, owner và vai trò trước execution. Với scope chọn theo tag động, phải ghi lại **danh sách ID thực tại thời điểm bắt đầu** để tránh cập nhật nhầm máy vừa được gắn tag.

### 4.2. Giới hạn đồng thời

- **Dev:** có thể tự động nhiều hơn nhưng vẫn phải tách khỏi staging/prod.
- **Staging:** áp dụng trước prod, quan sát tương thích package/runtime.
- **Prod stateless:** canary một máy, sau đó từng batch nhỏ, khác AZ khi có thể.
- **Prod stateful hoặc cluster quorum:** trình tự do owner dịch vụ quyết định; cần backup/failover/PDB/quorum chuyên biệt.
- **Chỉ một ECS:** reboot chắc chắn có khoảng gián đoạn trừ khi tạo thêm replica và chuyển traffic trước.

Stateful service trên ECS cần đánh giá riêng, ví dụ PostgreSQL tự quản có replication khác một API stateless có thể thay host. Không lấy max concurrency từ số lượng máy đơn thuần; phải xét **capacity còn lại khi một host không phục vụ**.

### 4.3. RAM và danh tính

Tách quyền:

1. Người tạo/duyệt change được xem scope và gate.
2. Role OOS được chạy workflow và thao tác cloud cần thiết trên các ECS đã cho phép.
3. Người/role xem bằng chứng chỉ cần quyền đọc OOS/Cloud Assistant/log.
4. Runtime application role chỉ được gọi RDS/OSS/KMS theo chức năng ứng dụng.

Không dùng RAM AccessKey của tài khoản chủ cho automation và không để secret trong script/command line. Các API action cần cấp phụ thuộc chính xác vào template, cơ chế assume role và dịch vụ đích; kiểm tra policy theo deployment thực tế.

## 5. Preflight và cơ chế dự phòng

Trước khi cài bất kỳ package nào, thực hiện:

1. Xác minh **change ID**, approval, account/region và target ID đúng với danh sách đã chốt.
2. Kiểm tra OS/architecture/package manager, trạng thái Cloud Assistant Agent và quyền thực thi.
3. Kiểm tra số lượng target healthy, CPU, bộ nhớ, disk, inode, `/boot`, log và khả năng truy cập repository.
4. Xác nhận không có tác vụ update khác đang giữ package manager lock; không xóa lock tùy tiện.
5. Quét/dry-run bản vá, nhận diện package có nguy cơ thay kernel, glibc, OpenSSL, Java runtime, network driver.
6. Tạo snapshot/image hoặc kiểm chứng phương án phục hồi phù hợp, chờ tác vụ backup hoàn tất.
7. Chạy baseline health của ứng dụng và đo SLO trước bảo trì.
8. Chốt timeout, số retry tối đa, batch size, stop-on-failure và người trực để xử lý.

Một mẫu change record:

~~~text
Change: CHG-EXAMPLE-2026-004
Target: prod / ap-southeast-1 / orders-api ECS list
Patch baseline: security-reviewed
Window: 2026-12-01 01:00-03:00 Asia/Ho_Chi_Minh (minh họa)
Canary: i-prod-app-a
Max concurrency: 1
Expected reboot: theo kết quả bản vá
Recovery point: snapshot/image ID đã hoàn tất
Gates: OS, readiness, smoke, ALB healthy, SLO
Abort: reboot timeout, patch failure, 5xx tăng hoặc lỗi nghiệp vụ
Owner: Platform On-call
Approval: Release manager
Evidence: OOS execution ID, invocation IDs, logs và metrics
~~~

Cửa sổ và ID trong ví dụ là dữ liệu minh họa, không phải lịch thực tế. Không lưu password hoặc token trong ticket.

## 6. Tổ chức OOS workflow theo bước có thể kiểm chứng

Một workflow tổng quát:

~~~yaml
# PSEUDOCODE MINH HỌA: KHÔNG PHẢI OOS TEMPLATE YAML CÓ THỂ CHẠY
input:
  changeId: CHG-EXAMPLE-2026-004
  approvedInstanceIds: [i-prod-app-a, i-prod-app-b]
  region: ap-southeast-1
  maxConcurrency: 1
  stopOnFailure: true
steps:
  - verifyApprovalAndScope
  - collectBaselineAndScan
  - verifyRecoveryPoint
  - forEachInstance:
      - drainTraffic
      - installApprovedPatches
      - rebootIfRequired
      - waitForInstanceAndAgent
      - checkOSAndPackages
      - checkApplicationReadiness
      - restoreTraffic
      - verifySloGate
  - writeEvidenceReport
~~~

**Đây là mô hình logic**, không phải tên action hay cú pháp chính thức của OOS. Khi thực thi, chọn OOS template/action có thật trong phiên bản đang dùng, xác định input/output, phân quyền RAM, giới hạn concurrent và cơ chế error handling.

Cần quy định:

- **Timeout từng bước:** quét, tải gói, cài, reboot, chờ readiness và đo metrics.
- **Retry có giới hạn:** dành cho lỗi mạng tạm thời; không retry mù quáng package installation hoặc reboot.
- **Idempotency:** chạy lại kiểm tra không làm thay dữ liệu hoặc lặp reboot không cần thiết.
- **Stop-on-failure:** không bảo trì batch tiếp khi canary chưa đạt.
- **Bằng chứng:** mỗi step lưu trạng thái, thời điểm, target và kết quả không chứa bí mật.
- **Rollback chỉ khi phù hợp:** không tự restore snapshot/downgrade OS khi nguyên nhân còn chưa rõ.

## 7. Linux ECS: scan và đánh giá bản vá

### 7.1. Kiểm tra OS và sức khỏe trước sửa đổi

Ví dụ Shell script **chỉ đọc**:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail
echo "`= identity and OS `="
hostname
date -Is
cat /etc/os-release
uname -r

echo "`= capacity `="
df -h /
df -h /boot 2>/dev/null || true
df -i /
free -h

echo "`= application service `="
systemctl is-active --quiet orders-api

echo "`= readiness `="
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:8080/actuator/health/readiness >/dev/null

echo "PREFLIGHT=PASS"
~~~

Giả định ứng dụng đã bật Spring Boot Actuator readiness ở URL trên. Nếu service/endpoint chưa có, thay đúng tên service và đường health của môi trường. Khi health cần authentication, dùng cơ chế cấp danh tính ngắn hạn thay vì hardcode token.

### 7.2. Package manager và exit code

| Hệ điều hành | Lệnh xem bản cập nhật | Lưu ý |
| --- | --- | --- |
| Alibaba Cloud Linux 3 / RHEL-like mới | `dnf check-update`; `dnf updateinfo list security` | Phụ thuộc metadata advisory trong repo |
| RHEL/CentOS/Alibaba Cloud Linux đời cũ | `yum check-update` | Support và phạm vi advisory tùy OS |
| Ubuntu/Debian | `apt list --upgradable`; `apt-get -s upgrade` | Lệnh upgrade có thể bao gồm bản vá không phải security |

Ví dụ rà soát Ubuntu/Debian:

~~~bash
sudo apt-get update
sudo apt-get -s upgrade
apt list --upgradable
# Lệnh thực thi sau khi đã được duyệt:
# sudo apt-get upgrade
~~~

Ví dụ rà soát dòng RPM:

~~~bash
# check-update có thể trả mã 100 khi CÓ bản cập nhật.
sudo dnf check-update || test "$?" -eq 100
sudo dnf updateinfo list security || true
sudo dnf upgrade --security --assumeno
# Chỉ được cài nếu baseline/repo cho phép:
# sudo dnf upgrade --security -y
~~~

Không xem `apt-get upgrade` là cơ chế "security-only" nếu repo/pinning chưa được thiết kế cho yêu cầu đó. Không dùng `|| true` để che lỗi ở bước install thật. Script phải phân biệt mã thoát của lệnh scan với lỗi khi cài package.

### 7.3. Reboot đúng điều kiện

Một số gói mới sẽ không có hiệu lực đầy đủ khi host chưa reboot/restart. Ví dụ:

~~~bash
# Ubuntu có thể tạo marker khi reboot cần thiết.
if test -f /var/run/reboot-required; then
  echo "reboot-required"
fi

# Một số hệ RPM có lệnh needs-restarting nếu cài gói hỗ trợ.
if command -v needs-restarting >/dev/null 2>&1; then
  needs-restarting -r || true
fi

echo "current kernel: $(uname -r)"
echo "boot id: $(cat /proc/sys/kernel/random/boot_id)"
~~~

Marker/lệnh này chỉ là **tín hiệu**, cần đối chiếu yêu cầu cụ thể của bản vá. Trong workflow production, phải xử lý mã thoát của `needs-restarting` theo tài liệu OS và không mặc định mọi nonzero đều giống nhau.

Trước reboot, rút host khỏi ALB server group hoặc dùng cơ chế traffic drain được hỗ trợ; đợi request đang chạy hoàn tất theo thời gian quy định. Sau reboot, đợi **instance chạy, agent trở lại, kernel version đúng, dịch vụ Ready và target ALB healthy**.
## 8. Windows ECS: kiểm tra trước và sau bảo trì

Windows Server có cơ chế Windows Update, patch catalog, cập nhật tích lũy và trạng thái pending reboot khác Linux. Không giả định mọi Windows ECS có sẵn PowerShell cmdlet `Install-WindowsUpdate`: cmdlet này thường do module ngoài như `PSWindowsUpdate` cung cấp. Ưu tiên Patch Manager/công cụ quản lý Windows Update phù hợp và kiểm tra hệ điều hành được hỗ trợ.

Ví dụ script **chỉ đọc** chạy qua Cloud Assistant với quyền cần thiết:

~~~powershell
$ErrorActionPreference = 'Stop'

Write-Output '`= OS `='
Get-CimInstance Win32_OperatingSystem |
  Select-Object Caption, Version, BuildNumber, LastBootUpTime

Write-Output '`= recent hotfixes `='
Get-HotFix | Sort-Object InstalledOn -Descending |
  Select-Object -First 15 HotFixID, Description, InstalledOn

Write-Output '`= service `='
Get-Service -Name 'OrdersApi' |
  Select-Object Name, Status, StartType

Write-Output '`= readiness `='
$response = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:8080/actuator/health/readiness' -TimeoutSec 5
if ($response.StatusCode -ne 200) {
  throw 'App readiness failed'
}
Write-Output 'POSTCHECK_APP=PASS'
~~~

`OrdersApi` và readiness endpoint chỉ là ví dụ; đổi theo ứng dụng thực. `Get-HotFix` không nhất thiết liệt kê tất cả các loại update của Windows, vì vậy để kết luận compliance phải dùng thông tin cập nhật có thẩm quyền phù hợp hệ điều hành và patch tool đã chọn.

Đọc sự kiện hệ thống gần thời gian reboot:

~~~powershell
$since = (Get-Date).AddHours(-3)
Get-WinEvent -FilterHashtable @{
  LogName = 'System'
  StartTime = $since
  Level = 2, 3
} -MaxEvents 40 |
  Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message
~~~

Chỉ lưu bản ghi cần thiết, loại bỏ dữ liệu nhạy cảm. Nếu việc vá Windows yêu cầu reboot, kiểm tra `LastBootUpTime` thay đổi và xác nhận service sau khi agent hoạt động trở lại.

## 9. Hậu kiểm sau bảo trì phải có nhiều lớp

Các kiểm tra cần chạy **sau khi cài bản vá và sau reboot nếu cần**. Cách đánh giá chỉ dựa vào sự sống của ECS hoặc lệnh `systemctl` là chưa đủ.

### 9.1. Lớp máy chủ

- ECS ở trạng thái được phép phục vụ, Cloud Assistant Agent trở lại và các tác vụ cập nhật kết thúc.
- OS/kernel/build và các gói mục tiêu ở phiên bản đúng; không còn yêu cầu reboot chưa xử lý.
- Đĩa, inode, memory và filesystem ổn định; không phát sinh kernel panic, OOM hay disk error.
- DNS, route, đồng bộ thời gian và kết nối tới các endpoint cần thiết hoạt động.
- Không có package lock, quy trình cài đặt dở dang hoặc dịch vụ nền tảng quan trọng bị vô hiệu.

Với Linux, có thể so sánh `/proc/sys/kernel/random/boot_id` trước/sau để xác minh reboot thực sự diễn ra. Nhưng reboot thành công không có nghĩa ứng dụng đã phục vụ được.

### 9.2. Lớp ứng dụng và phụ thuộc

- Process đang chạy, cổng được mở và log không có exception mới.
- Readiness endpoint đạt; startup/liveness check không gây restart loop.
- Kết nối RDS/Redis/OSS và các API nội bộ bằng danh tính runtime hợp lệ.
- Nếu bản vá thay TLS/OpenSSL/JDK hoặc driver, kiểm tra handshake và kết nối cơ sở dữ liệu.
- Thực hiện smoke test read-only hoặc trên dữ liệu kiểm thử; không gây tác dụng phụ trong production.

Ví dụ hậu kiểm tối thiểu trên Linux:

~~~bash
#!/usr/bin/env bash
set -Eeuo pipefail

systemctl is-active --quiet orders-api
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:8080/actuator/health/readiness >/dev/null
curl --fail --silent --show-error --max-time 5 \
  http://127.0.0.1:8080/version >/dev/null

echo "POSTCHECK=PASS"
~~~

URL `/version` cần có thật ở ứng dụng hoặc phải thay bằng một smoke test tương ứng. Không in response có thể chứa dữ liệu nhạy cảm. Bước Cloud Assistant/OOS phải ghi nhận exit code của toàn bộ script; không chỉ kiểm tra script được gửi.

### 9.3. Lớp traffic và nghiệp vụ

Sau khi host đạt readiness:

1. Đưa target trở lại ALB/SLB bằng quy trình phù hợp với server group và cơ chế drain của dịch vụ.
2. Đợi load balancer ghi nhận backend khỏe.
3. Gửi request qua **đường truy cập thực tế của người dùng**, bao gồm routing, TLS và authentication thích hợp.
4. So sánh 5xx, timeout, p95 latency, error logs và kết nối RDS với baseline.
5. Quan sát trong một khoảng đủ mẫu rồi mới cho phép batch tiếp theo.

| Tín hiệu | Cách kiểm | Ý nghĩa |
| --- | --- | --- |
| System/Instance health | ECS monitor, Cloud Assistant | Máy và agent hoạt động |
| App readiness | HTTP probe nội bộ | App sẵn sàng xử lý request |
| ALB target health | Server group + monitor | Backend đang nhận traffic hợp lệ |
| HTTP error rate | ALB/SLS/ARMS | Tác động tới người dùng |
| p95 latency | Monitoring có đủ số mẫu | Thời gian xử lý sau vá |
| DB connection failures | Application logs/metrics | Phụ thuộc backend còn hoạt động |
| Package/kernel version | OS inventory | Bản vá thực sự có hiệu lực |
| Compliance | Patch scan sau install | Mức tuân thủ baseline |

Đừng đặt ngưỡng "0 lỗi tuyệt đối" nếu baseline dịch vụ có tỷ lệ lỗi nền và tải biến động. Ngưỡng SLO phải có cửa sổ đo, số mẫu tối thiểu và người sở hữu phê duyệt.

## 10. Bảo trì theo canary và từng batch

Với hai ECS A/B ở nhiều AZ phía sau ALB:

~~~mermaid
sequenceDiagram
    participant W as OOS workflow
    participant L as ALB
    participant A as ECS A
    participant B as ECS B
    participant M as Monitoring
    W->>M: Đọc baseline, đảm bảo đủ healthy targets
    W->>L: Drain ECS A
    W->>A: Backup/scan/install/reboot nếu cần
    A-->>W: OS và readiness PASS
    W->>L: Đưa ECS A vào traffic
    W->>M: Quan sát ALB và SLO
    alt Canary đạt
        M-->>W: GO
        W->>L: Drain ECS B
        W->>B: Patch + reboot + postcheck
        B-->>W: PASS
        W->>L: Đưa ECS B vào traffic
    else Canary lỗi
        M-->>W: NO-GO
        W->>W: Stop, lưu bằng chứng và thông báo
    end
~~~

Quy tắc:

- Không drain A nếu B đang unhealthy hoặc không đủ capacity chịu tải.
- Không reboot B cho đến khi A thật sự trở lại trạng thái healthy và hoàn thành thời gian quan sát.
- Không tự retry reboot khi job đã timeout nhưng instance còn trong quá trình khởi động.
- Không coi kết quả `HTTP 200` từ localhost là thay thế hoàn toàn kết quả qua ALB.
- Giới hạn batch theo kiến trúc; với hệ quorum-based cần bảo đảm quorum chứ không dựa vào công thức chung.
- Nếu chỉ có một ECS, phải chuẩn bị downtime được chấp thuận hoặc bổ sung replica trước bảo trì.

### 10.1. Cổng GO/NO-GO

| Điều kiện | GO | NO-GO |
| --- | --- | --- |
| Package | Gói mục tiêu đúng phiên bản | Cài đặt lỗi/thiếu bản vá |
| Reboot | Đã reboot nếu cần, OS khỏe | Boot lỗi, pending reboot chưa xử lý |
| Service | Systemd/Windows Service + readiness PASS | Service fail hoặc health timeout |
| Traffic | ALB healthy, capacity đủ | Target unhealthy hoặc giảm capacity |
| SLO | Error và latency trong ngưỡng | Số liệu xấu đi ngoài ngưỡng |
| Recovery | Có phương án phục hồi hợp lệ | Không có recovery path phù hợp |

Quyết định này phải được ghi bằng chứng, không thay đổi ngưỡng trong lúc bảo trì chỉ để tạo kết quả PASS.
## 11. Rollback, khôi phục và những giới hạn quan trọng

**Rollback hệ điều hành không giống rollback JAR/container image.** Không có một lệnh chung để hoàn tác an toàn mọi bản vá.

| Thay đổi | Phương án khả thi | Rủi ro |
| --- | --- | --- |
| Package ứng dụng | Deploy artifact trước đó | Tương thích với OS mới và dữ liệu hiện tại |
| Linux package | Downgrade phiên bản cũ nếu repo hỗ trợ | Dependency và script cài đặt có thể không đảo ngược |
| Linux kernel | Chọn kernel cũ đã kiểm thử hoặc phục hồi image | Kernel modules, driver, bootloader |
| Windows cumulative update | Gỡ cập nhật nếu Windows cho phép | Nhiều bản vá không gỡ được hoặc cần reboot dài |
| ECS OS disk | Khôi phục snapshot/image, thay instance | Mất ghi chép sau snapshot, IP/identity khác |
| ECS stateless | Thay host bằng image được kiểm thử qua IaC/Auto Scaling | Capacity/quota, cấu hình runtime và health warm-up |
| Dữ liệu stateful | Quy trình backup/restore riêng đã diễn tập | RPO/RTO và tính nhất quán dữ liệu |

**Snapshot chỉ là recovery point**, không phải bằng chứng rằng phục hồi không mất dữ liệu. Với data disks hoặc database tự quản đang ghi liên tục, snapshot crash-consistent có thể thiếu tính nhất quán ứng dụng. Phải xác định RPO/RTO, backup nhất quán và quy trình khôi phục cụ thể.

Khi canary lỗi, dừng batch còn lại, giữ host lỗi ngoài traffic nếu đã có đủ capacity, thu log và xem nguyên nhân. Sau đó mới chọn restore, reimage, rollback package hay **forward-fix**. Không tự restore snapshot lên dữ liệu đang ghi hoặc force-downgrade kernel chỉ vì một probe timeout.

### 11.1. Sự cố cần dừng ngay

- Patch script không hoàn tất hoặc exit code thất bại.
- Kernel/package mới đã cài nhưng host không reboot thành công trong timeout.
- Đĩa đầy, filesystem lỗi, agent mất liên lạc kéo dài.
- Service lỗi, readiness thất bại, lỗi kết nối RDS tăng.
- ALB không phục hồi healthy target hoặc HTTP 5xx/p95 vượt gate.
- Không còn đủ healthy replicas cho batch kế tiếp.
- Phạm vi instance hoặc account thực tế khác change ticket.

Một hệ thống tốt cần **dừng an toàn** và báo rõ phần nào đã thay đổi, phần nào chưa thay, ai xử lý bước kế tiếp.

## 12. Giám sát, audit và báo cáo tuân thủ

### 12.1. Nguồn bằng chứng

| Nguồn | Dữ liệu cần giữ |
| --- | --- |
| Change ticket | Lý do, scope, người phê duyệt, lịch và recovery plan |
| OOS | Template/version, execution ID, trạng thái từng bước |
| Cloud Assistant | Command/invocation ID, target, exit code, thời điểm và lỗi |
| ECS inventory | OS/kernel/package trước sau, reboot, host health |
| Snapshot/Image | Recovery point ID, thời gian hoàn tất, phép thử phục hồi |
| ALB | Backend target health và hiệu năng traffic |
| CloudMonitor | Alarm, CPU, memory, disk, latency |
| SLS/ARMS | Log ứng dụng, trace, HTTP 5xx, RDS connection errors |
| ActionTrail | Dấu vết API/cloud-console trong phạm vi được ghi nhận |
| Patch Manager | Scan/compliance khi tính năng hỗ trợ host/OS |

ActionTrail **không thay thế** stdout/stderr, package inventory hoặc log ứng dụng. Dữ liệu báo cáo cần có quyền đọc/ghi, thời gian lưu và mã hóa phù hợp; loại bỏ secrets khỏi script output.

Ví dụ báo cáo nội bộ sau maintenance:

~~~json
{
  "changeId": "CHG-EXAMPLE-2026-004",
  "region": "ap-southeast-1",
  "environment": "staging",
  "instanceId": "i-lab-stg-01",
  "oosExecutionId": "example-execution-id",
  "cloudAssistantStatus": "Finished",
  "patchScan": "PASS",
  "kernelChecked": true,
  "rebootPerformed": true,
  "osHealth": "PASS",
  "applicationReadiness": "PASS",
  "albTarget": "PASS",
  "sloGate": "PASS",
  "decision": "GO"
}
~~~

Đây là **schema minh họa do đội vận hành định nghĩa**, không phải phản hồi API OOS hay Cloud Assistant.

### 12.2. Chỉ số dài hạn

- **Patch coverage:** số ECS trong inventory được kiểm tra và áp baseline đúng hạn.
- **Compliance rate:** tỷ lệ host đạt baseline theo loại OS và mức rủi ro.
- **Patch lead time:** từ khi có bản vá được phê duyệt đến lúc triển khai.
- **Change failure rate:** tỷ lệ đợt bảo trì khiến dịch vụ suy giảm hoặc phải phục hồi.
- **MTTR:** thời gian khôi phục sau sự cố bảo trì.
- **Postcheck coverage:** tỷ lệ host được kiểm tra đủ OS, app, traffic và SLO.
- **Evidence completeness:** tỷ lệ change có approval, execution, kết quả và chữ ký nghiệm thu.

Máy chưa hỗ trợ bản vá, đang bị giữ theo exception hoặc chưa được reboot cần có trạng thái riêng; không tính nhầm là compliant.

## 13. Bảo trì ACK, RDS và SAE: phân biệt trách nhiệm

### 13.1. ACK

Với **Container Service for Kubernetes (ACK)**:

- Nếu cần nâng OS **worker node**, ưu tiên quy trình nâng cấp/cập nhật node pool được ACK hỗ trợ, kết hợp cordon/drain, PodDisruptionBudget, capacity và rollout.
- Nếu cập nhật **Kubernetes control plane**, dùng khả năng nâng cấp cụm được sản phẩm hỗ trợ.
- Nếu vá **thư viện bên trong container**, cần cập nhật base image, build/push image mới và rollout Deployment/GitOps. Vá kernel host không làm image bên trong container tự đổi.
- Nếu có **stateful workloads**, phải bảo vệ volume, quorum, leader election và thứ tự drain pod.

Không dùng một lệnh reboot Cloud Assistant chạy đồng loạt trên mọi node ACK mà bỏ qua mô hình node pool và PDB.

### 13.2. ApsaraDB RDS

RDS là dịch vụ DB được quản lý. Cần xem maintenance window, thông báo vá engine/host, phương án backup/failover và retry của ứng dụng theo tính năng engine/edition. Sau maintenance, kiểm tra kết nối, query, độ trễ, trạng thái replication và error logs. Không coi ECS script là công cụ vá OS của RDS.

### 13.3. SAE/serverless

**Serverless App Engine (SAE)** quản lý hạ tầng runtime phía dưới ứng dụng. Đội phát triển thường cập nhật artifact/base image/runtime được hỗ trợ rồi redeploy qua pipeline, theo dõi release strategy, health và application metrics. Không thể chạy Cloud Assistant lên host nền tảng mà khách hàng không sở hữu.

Quy tắc ra quyết định: xác định **ai là chủ sở hữu lớp được vá**, sau đó chọn công cụ của dịch vụ tương ứng.

## 14. Xử lý sự cố thường gặp

| Triệu chứng | Nguyên nhân có khả năng | Hướng xử lý |
| --- | --- | --- |
| OOS chạy nhầm nhóm máy | Lọc tag/region/account không chặt | So khớp target IDs trước execution, dừng workflow |
| AccessDenied | RAM role thiếu quyền / sai trust | Xác nhận role, action/resource scope, service permissions |
| Agent không chạy lệnh | Cloud Assistant Agent offline, host/network lỗi | Kiểm tra agent, instance state, invocation status |
| API báo thành công nhưng package không đổi | Chưa poll kết quả hoặc script che lỗi | Xem exit status, stderr, package inventory |
| Scan RPM trả 100 khiến pipeline FAIL | `dnf check-update` báo có update bằng code 100 | Xử lý riêng mã của lệnh scan |
| Update bị treo | Package manager lock, repo/network, disk | Kiểm tra tác vụ đang chạy, không xóa lock tùy tiện |
| Reboot xong service vẫn lỗi | Runtime/JDK/TLS/driver/credential ảnh hưởng | System logs, application logs, dependency và smoke |
| Máy ping được nhưng ALB unhealthy | Port, health path, security group, app chưa ready | ALB target health, routing và readiness |
| Compliance PASS nhưng kernel cũ | Chưa reboot hoặc kernel mới chưa được chọn | `uname -r`, boot ID, release notes |
| Host mới bị vá ngoài kế hoạch | Dynamic tag và schedule chồng lấn | Freeze target IDs, rà lịch OOS |
| Rollback mất dữ liệu | Snapshot không nhất quán hoặc quá cũ | Backup application-consistent, RPO/RTO và restore plan |
| Toàn bộ pool reboot | Max concurrency sai hoặc hai workflow trùng | Giới hạn batch, lock/điều phối và stop-on-failure |

## 15. Bài thực hành: canary hai ECS

### 15.1. Điều kiện

Trong tài khoản **lab** không có dữ liệu production, tạo hai ECS Linux cùng ứng dụng demo có health endpoint, OOS/Cloud Assistant, RAM role giới hạn quyền và dashboard quan sát. Có thể thêm ALB để luyện drain/restore traffic. Chuẩn bị recovery point và mức ngân sách/thời gian lab phù hợp.

### 15.2. Các bước

1. Ghi account/region/instance IDs, OS version, package manager, Cloud Assistant Agent status, role của từng ECS.
2. Tạo change ticket lab, scope bản vá nhỏ đã được duyệt, chọn ECS A là canary và đặt concurrency=1.
3. Chạy preflight phần 7.1 trên cả hai máy; lưu version, disk, health và metrics baseline.
4. Tạo snapshot/image hoặc xác minh cách dựng lại máy lab; ghi ID và trạng thái backup hoàn tất.
5. Quét bản vá bằng Patch Manager nếu host được hỗ trợ hoặc bằng Cloud Assistant script; xem dry-run.
6. Với ECS A, drain traffic nếu có ALB; chạy cập nhật gói đã phê duyệt; lưu invocation/execution ID.
7. Reboot khi cần, kiểm tra kernel/package thật, boot ID, agent, `systemctl` và readiness.
8. Đưa ECS A về ALB, theo dõi health, lỗi HTTP và thời gian phản hồi trong cửa sổ quan sát.
9. Nếu canary đạt tất cả gate, lặp lại với ECS B. Nếu không, workflow phải NO-GO và **không** tác động ECS B.
10. Dùng bước kiểm tra giả lập trả lỗi hoặc endpoint health không tồn tại để thử stop-on-failure mà không làm hỏng OS.
11. Thu đủ evidence, đối chiếu trước/sau và dọn tài nguyên lab theo quy trình.

### 15.3. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng |
| --- | --- |
| Scope được kiểm soát | Change ID, region, danh sách ECS ID, người duyệt |
| Preflight có kết quả | OS, disk, package manager, health trước bảo trì |
| Có recovery | Snapshot/image hoặc runbook khôi phục đã kiểm chứng |
| Canary trước batch 2 | Execution timeline cho thấy A hoàn tất trước khi B bắt đầu |
| Cài đúng bản vá | Package inventory/compliance thay đổi đúng phạm vi |
| Reboot có điều kiện | Thông tin boot/kernel sau bảo trì |
| Hậu kiểm đầy đủ | OS, agent, service, readiness, ALB/SLO nếu có |
| Dừng khi lỗi | Bước thử lỗi khiến batch tiếp không chạy |
| Audit và bảo mật | Logs, invocation, change record không chứa secrets |

## 16. Những câu hỏi tự kiểm tra

1. Vì sao Cloud Assistant trả invocation ID chưa đủ chứng minh bản vá đã được cài?
2. Phân biệt scan, install và baseline trong Patch Manager?
3. Sau nâng kernel, `uname -r` vẫn hiển thị version cũ. Tình huống nào cần kiểm tra?
4. Một ứng dụng có hai ECS và một ALB. Vì sao phải drain, hậu kiểm và quan sát SLO trước khi vá ECS thứ hai?
5. Vì sao lệnh `apt-get upgrade` không mặc nhiên là security-only?
6. Khi ALB báo unhealthy nhưng systemd active, nên tìm nguyên nhân ở đâu?
7. Vì sao rollback OS package khác khôi phục artifact ứng dụng?
8. Trường hợp nào phải dùng cơ chế maintenance của ACK node pool hoặc RDS thay vì script trên ECS?
9. Nếu canary fail vì không kết nối RDS được, workflow tự động nên xử lý batch tiếp theo như thế nào?
10. Báo cáo change cần bằng chứng nào để chứng minh kết quả đủ điều kiện đóng ticket?

**Gợi ý:** (1) Phải poll invocation và kiểm tra exit code/package. (2) Baseline xác định bản vá hợp lệ; scan tìm thiếu; install mới thay đổi host. (3) Có thể cần reboot hoặc kernel mới chưa được boot. (4) Không làm mất đồng thời toàn bộ backend và phải bảo đảm người dùng còn được phục vụ. (5) Nó phụ thuộc repo/policy và có thể cập nhật gói không phải security. (6) Health path, cổng, config, mạng, ALB và dependency. (7) Không phải package nào cũng downgrade an toàn, snapshot còn có rủi ro dữ liệu. (8) Khi Alibaba Cloud quản lý lớp nền tảng đó. (9) Dừng, lưu evidence, cảnh báo, không patch tiếp. (10) Scope, approval, execution, version trước/sau, postcheck, SLO và recovery record.

## 17. Checklist vận hành production

- [ ] Inventory cập nhật, mọi target có owner, environment, OS và vai trò.
- [ ] Patch baseline và lịch được phê duyệt, có giới hạn scope theo RAM và instance IDs.
- [ ] Preflight xác minh Agent, package repository, disk, backup và health nền.
- [ ] Mô hình canary và batch có concurrency giới hạn, timeout và stop-on-failure.
- [ ] ALB/SLB drain và restore được kiểm tra với đủ capacity.
- [ ] Reboot chỉ khi cần và có xác minh OS/kernel/agent sau reboot.
- [ ] Hậu kiểm có OS, app readiness, smoke test, traffic và metrics/SLO.
- [ ] Rõ chủ thể phê duyệt GO/NO-GO và người xử lý sự cố.
- [ ] Recovery plan và RPO/RTO được đánh giá thực tế, nhất là với stateful data.
- [ ] Lưu kết quả OOS/Cloud Assistant, CloudMonitor/SLS và change record có kiểm soát.
- [ ] ACK, RDS và SAE được bảo trì bằng phương thức phù hợp với quyền sở hữu của từng dịch vụ.

## 18. Tài liệu tham khảo

Đối chiếu chức năng/edition, OS hỗ trợ, action template và hạn mức trên trang tài liệu chính thức trước khi thực hiện. Link dưới đây là **điểm tra cứu theo dịch vụ**, không thay cho tài liệu đúng version của instance.

1. [Alibaba Cloud CloudOps Orchestration Service (OOS)](https://www.alibabacloud.com/help/en/oos/) — template, execution, lịch và quản lý bản vá.
2. [Elastic Compute Service](https://www.alibabacloud.com/help/en/ecs/) — vận hành ECS, snapshot, reboot và máy ảo.
3. [ECS Cloud Assistant](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10) — chạy script, agent và theo dõi kết quả.
4. [ECS RunCommand API](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runcommand) — tạo lệnh, trạng thái và giới hạn.
5. [CloudMonitor](https://www.alibabacloud.com/help/en/cms/) — monitoring và alert.
6. [Simple Log Service](https://www.alibabacloud.com/help/en/sls/) — log vận hành và phân tích.
7. [ActionTrail](https://www.alibabacloud.com/help/en/actiontrail/) — audit thao tác API/cloud.
8. [Server Load Balancer / ALB](https://www.alibabacloud.com/help/en/slb/) — backend health và traffic.
9. [Container Service for Kubernetes](https://www.alibabacloud.com/help/en/ack/) — node pool, upgrade và rolling maintenance.
10. [ApsaraDB RDS](https://www.alibabacloud.com/help/en/rds/) — maintenance window và backup/restore.
11. [Serverless App Engine](https://www.alibabacloud.com/help/en/sae/) — lifecycle của ứng dụng.
12. [Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — phân quyền tài khoản và role.
