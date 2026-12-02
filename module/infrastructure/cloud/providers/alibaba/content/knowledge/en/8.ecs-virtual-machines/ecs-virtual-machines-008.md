# Cấu hình hệ điều hành, đồng bộ thời gian và bản vá trên Alibaba Cloud ECS

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trách nhiệm của Alibaba Cloud và người quản trị đối với guest operating system trên Elastic Compute Service (ECS).
2. Chọn Linux/Windows image còn được hỗ trợ và khởi tạo cấu hình qua cloud-init, Vminit, User Data.
3. Kiểm tra hostname, tài khoản, SSH/RDP, firewall, network, disk và dịch vụ vận hành.
4. Phân biệt system clock, RTC, timezone và NTP; cấu hình chrony trên Linux và Windows Time (W32Time) trên Windows Server.
5. Quản lý bản vá theo baseline, lịch bảo trì, snapshot/backup, canary, reboot và rollback.
6. Dùng Cloud Assistant và CloudOps Orchestration Service (OOS) Patch Management để quản lý nhiều ECS an toàn, giám sát và kiểm soát chi phí.

## 1. ECS Running chưa đồng nghĩa sẵn sàng cho production

Trong module **CLOUD_PROVIDERS_ALIBABA**, một API Spring Boot có thể chạy trên ECS, kết nối ApsaraDB RDS, lưu tệp vào OSS và nhận request qua ALB. Alibaba Cloud cung cấp máy ảo và hạ tầng nền, nhưng người vận hành vẫn chịu trách nhiệm chọn image, bảo vệ guest OS, cập nhật package và kiểm tra hoạt động ứng dụng.

Ví dụ ECS có trạng thái Running nhưng có thể vẫn chứa:

- Kernel hoặc OpenSSL chưa được vá lỗ hổng bảo mật.
- Clock skew khiến JWT, TLS certificate và STS token không hợp lệ.
- SSH/RDP public với quyền quản trị quá rộng.
- Service ứng dụng không tự khởi động sau reboot.
- Thiếu snapshot, monitoring, rollback plan và lịch cập nhật.

**Mô hình trách nhiệm chung:** Alibaba Cloud vận hành hạ tầng vật lý, hypervisor và dịch vụ ECS trong phạm vi cam kết. Khách hàng quản trị guest OS, package, user, cấu hình firewall, quyền truy cập, ứng dụng, dữ liệu và chiến lược phục hồi. Tự động hóa không loại bỏ trách nhiệm đánh giá và phê duyệt bản vá.

~~~mermaid
flowchart TB
    A["ECS instance / VPC / disk / image"] --> B["Guest OS Linux hoặc Windows"]
    B --> C["Initialization: cloud-init / Vminit / User Data"]
    C --> D["Accounts, SSH/RDP, OS firewall, services"]
    D --> E["NTP: chrony / W32Time"]
    E --> F["Package/kernel/Windows updates"]
    F --> G["Cloud Assistant / OOS Patch Management"]
    G --> H["Logs, snapshots, monitoring, rollback"]
~~~

| Công cụ | Dùng để | Không phải |
| --- | --- | --- |
| **Public/custom image** | Cung cấp hệ điều hành ban đầu | Hệ thống cập nhật OS tự động theo thời gian |
| **cloud-init** | Khởi tạo Linux từ metadata/User Data | Patch manager định kỳ |
| **Vminit** | Khởi tạo Windows theo plugin | Windows Update |
| **Cloud Assistant** | Chạy Shell/PowerShell/Bat command qua ECS console/API | Bảo đảm mọi command đều an toàn |
| **OOS Patch Management** | Scan, phê duyệt/cài patch theo baseline và lịch | Bảo đảm ứng dụng không lỗi sau cập nhật |
| **Security Center** | Phát hiện lỗ hổng/rủi ro | Tự sửa mọi lỗi bảo mật |
| **CloudMonitor/SLS/ActionTrail** | Metric, log, audit | Backup dữ liệu nghiệp vụ |

## 2. Chọn image và phiên bản hệ điều hành

Alibaba Cloud ECS có các dòng image theo khả năng hỗ trợ của Region/instance type: Alibaba Cloud Linux, Ubuntu, Debian, RHEL, Anolis OS, Rocky/AlmaLinux, SUSE, Windows Server và custom image. Trước khi tạo ECS, hãy kiểm tra:

1. OS còn được vendor hỗ trợ security patches, repository cập nhật hoạt động.
2. Kiến trúc CPU, disk/network drivers, instance family tương thích.
3. Java/JDK, thư viện native, agent Security Center, Cloud Assistant, backup được hỗ trợ.
4. cloud-init hoặc Vminit có sẵn và phù hợp với image.
5. License và chi phí của Windows/commercial OS.
6. Chính sách golden image: owner, ngày build, version, patch state và cách tạo lại.

**Image cũ không tự cập nhật bản vá mới.** Dùng Linux EOL trên workload mới có thể khiến hệ thống không còn nhận security update. Nếu OS đã hết hỗ trợ, phải lập kế hoạch chuyển sang release/distro phù hợp thay vì chỉ chạy một lệnh update.

### 2.1. Patch khác nâng cấp hệ điều hành

| Hình thức | Ví dụ | Ảnh hưởng cần chú ý |
| --- | --- | --- |
| Security patch | CVE của OpenSSL/OpenSSH | Restart service, tương thích |
| Package upgrade | Gói phần mềm trong release hiện tại | Dependency |
| Kernel upgrade | Kernel mới và boot vào kernel mới | Driver/bootloader, reboot |
| Windows cumulative update | Bản vá Windows Server | Dịch vụ, thời gian cài/restart |
| Major OS migration | Ubuntu LTS cũ sang LTS mới | Application test/migration |
| Replace OS/system disk | Chọn image OS mới trên ECS hiện hữu | Có thể mất dữ liệu trên system disk |

**Không dùng Replace Operating System như thao tác patch thông thường.** Tài liệu ECS mô tả thay OS qua thay system disk, có yêu cầu dừng/reboot và rủi ro dữ liệu cần đánh giá.

## 3. Khởi tạo và kiểm tra cấu hình hệ điều hành

### 3.1. Linux: cloud-init và User Data

Public Linux images của Alibaba Cloud có cloud-init mặc định. Nó đọc instance metadata/User Data để đặt hostname, cấu hình mạng, user, package hoặc chạy script theo tần suất của từng module. Với custom image di chuyển từ on-premises, phải xác minh datasource và cloud-init tương thích trước khi tự động tạo nhiều ECS.

Các lệnh chỉ đọc:

~~~bash
cat /etc/os-release
uname -r
hostnamectl
cloud-init --version
cloud-init status --long
systemctl status cloud-init --no-pager
~~~

Ví dụ cloud-config dành cho một **Ubuntu ECS lab**:

~~~yaml
#cloud-config
hostname: shop-dev-api-01
manage_etc_hosts: true
packages:
  - curl
  - jq
  - chrony
runcmd:
  - [ sh, -c, "echo 'initialized=yes' > /var/tmp/bootstrap-status" ]
~~~

- cloud-init có module chạy khi instance khởi tạo, một lần mỗi instance hoặc mỗi lần boot; không cho rằng mọi User Data chạy mỗi reboot.
- Không ghi AccessKey, mật khẩu database, SSH private key hoặc token vào User Data hay image dùng chung.
- Nên viết script idempotent, có log và kiểm tra trên image mục tiêu.
- Không tự chạy nâng cấp toàn bộ OS mỗi boot production: khó kiểm soát phiên bản và thời gian khởi động.
- Một số cấu hình hostname/network được cloud-init quản lý, có thể ghi đè thay đổi thủ công.

### 3.2. Windows: Vminit và Group Policy

Windows ECS dùng Vminit cho quá trình khởi tạo, bao gồm các plugin cấu hình hệ thống theo image. Nếu máy gia nhập Active Directory, chính sách domain có thể điều khiển user, firewall, NTP và Windows Update. Không gỡ Vminit hoặc tự ghi đè GPO nếu chưa xác minh tác động.

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
Get-ComputerInfo | Select-Object CsName, TimeZone
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Get-Service W32Time, wuauserv
~~~

### 3.3. Checklist sau khi ECS boot

| Cần xem | Linux | Windows |
| --- | --- | --- |
| OS/kernel/build | /etc/os-release, uname -r | Get-ComputerInfo |
| Hostname | hostnamectl | hostname/ComputerInfo |
| Đồng hồ | timedatectl, chronyc | w32tm, Get-TimeZone |
| Accounts | ecs-user, sudo, SSH key | Administrator, AD/RDP |
| Network | ip addr/route, DNS | Get-NetIPAddress, NetRoute |
| Disk | lsblk, df, blkid | Get-Disk, Get-Volume |
| Services | systemctl, journalctl | Get-Service, Event Viewer |
| Agent | cloud-init, Cloud Assistant | Vminit, Cloud Assistant |
| Backup | System/data disk snapshot | System/data disk snapshot |

### 3.4. Tài khoản và bảo vệ truy cập

Với Linux, ưu tiên SSH key và tài khoản thường như ecs-user nếu image hỗ trợ; dùng sudo khi cần quản trị. Chỉ mở TCP/22 cho VPN/Bastionhost/IP tin cậy, không bật root/password login đại trà. Trước khi sửa sshd, giữ một kết nối hợp lệ, chạy **sshd -t**, thử kết nối mới rồi mới đóng phiên cũ.

Với Windows, dùng mật khẩu mạnh, quản trị nhóm đặc quyền và chỉ cho RDP/TCP 3389 từ nguồn tin cậy. Không tắt Windows Firewall để chữa lỗi. Với truy cập API Alibaba Cloud từ ECS, ưu tiên **instance RAM role** và credential tạm thời thay vì AccessKey hardcode.

**Security group** ở lớp ECS/VPC và **OS firewall** là hai lớp khác nhau; một cổng được SG cho phép chưa chắc ứng dụng đang lắng nghe. Kiểm tra:

~~~bash
ss -lntup
ip -brief addr
ip route
df -h
sudo systemctl --failed
sudo journalctl -p err -b --no-pager
~~~

### 3.5. UTC và timezone không phải đồng bộ thời gian

Nên lưu timestamp log và dữ liệu giao dịch theo UTC trên hệ thống đa Region. Nếu tổ chức cần hiển thị giờ Việt Nam:

~~~bash
timedatectl status
timedatectl list-timezones | grep Ho_Chi_Minh

# Chỉ thay theo policy, sau khi kiểm tra lịch tác vụ:
# sudo timedatectl set-timezone Asia/Ho_Chi_Minh
~~~

Thay timezone chỉ thay biểu diễn local time, **không sửa clock skew**. Cron, systemd timer, Windows Task Scheduler và Java jobs phụ thuộc giờ local có thể thay lịch chạy sau khi đổi.

## 4. Đồng bộ thời gian cho ECS

Hệ điều hành có RTC (real-time clock), system clock do kernel duy trì và timezone dùng biểu diễn giờ. **NTP (Network Time Protocol)** điều chỉnh độ lệch so với nguồn thời gian chuẩn. Trong ứng dụng cần đo timeout, nên dùng **monotonic clock** thay vì lấy hiệu hai wall-clock timestamp khi đồng hồ có thể nhảy.

Clock skew gây hậu quả:

- TLS certificate có thể bị coi là chưa hiệu lực hoặc đã hết hạn.
- JWT/OAuth/STS temporary credentials thất bại vì các mốc nbf/exp.
- Timestamp ở ECS/ALB/RDS/OSS/SLS khó tương quan để điều tra.
- Cron, backup, job phân tán và lịch vá lỗi có thể chạy sai thời điểm.

NTP giúp giảm lệch giờ nhưng không bảo đảm thứ tự sự kiện tuyệt đối trong hệ phân tán; khi cần hãy dùng transaction ID, sequence number hoặc cơ chế ordering ở tầng ứng dụng.

### 4.1. NTP endpoint của Alibaba Cloud

Theo tài liệu ECS cập nhật **15/05/2026**, các domain nội bộ VPC IPv4 gồm:

~~~text
ntp.cloud.aliyuncs.com
ntp7.cloud.aliyuncs.com
ntp8.cloud.aliyuncs.com
ntp9.cloud.aliyuncs.com
ntp10.cloud.aliyuncs.com
ntp11.cloud.aliyuncs.com
ntp12.cloud.aliyuncs.com
~~~

Máy ở ngoài Alibaba Cloud có thể dùng các public endpoint như **ntp.aliyun.com**, **ntp1.aliyun.com** đến **ntp7.aliyun.com**. ECS trong VPC nên ưu tiên các domain nội bộ, cấu hình **nhiều nguồn** để dự phòng. NTP thường dùng UDP/123; kiểm tra DNS, outbound ACL/firewall, route nếu không đồng bộ được. Dịch vụ NTP của Alibaba Cloud được mô tả là miễn phí, public images thường có cấu hình sẵn nhưng vẫn phải xác minh.

### 4.2. Linux: chrony, ntpd và cách đọc trạng thái

Public Linux images mới thường dùng **chrony**, image cũ có thể dùng **ntpd**. Chỉ nên chạy một daemon điều khiển đồng hồ:

~~~bash
ps -C chronyd,ntpd -o comm=
timedatectl status
systemctl is-active chronyd 2>/dev/null || true
systemctl is-active chrony 2>/dev/null || true
systemctl is-active ntpd 2>/dev/null || true

chronyc tracking
chronyc sources -v
chronyc sourcestats -v
~~~

| Trường chronyc | Ý nghĩa |
| --- | --- |
| Reference ID/Ref time | Nguồn giờ và thời điểm tham chiếu |
| System time | Offset hiện tại so với NTP |
| Last offset/RMS offset | Sai lệch gần đây |
| Root delay/dispersion | Độ trễ và sai số tham chiếu |
| Leap status | Normal là tín hiệu đồng bộ thường thấy |

**Daemon active chưa chứng minh clock synchronized.** Cần nguồn có khả năng liên lạc, được chọn và offset nằm trong ngưỡng ứng dụng. Nếu đang dùng ntpd, kiểm tra bằng **ntpq -p** thay vì chỉ chronyc.

### 4.3. Linux: cấu hình chrony

| OS | File cấu hình | Service thường gặp |
| --- | --- | --- |
| Alibaba Cloud Linux, RHEL, CentOS, Anolis | /etc/chrony.conf | chronyd |
| Ubuntu, Debian | /etc/chrony/chrony.conf | chrony |

Các dòng server minh họa:

~~~text
server ntp.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
server ntp10.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
server ntp11.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
server ntp12.cloud.aliyuncs.com minpoll 4 maxpoll 10 iburst
~~~

**Quy trình:** sao lưu file, kiểm tra endpoint/UDP 123, thêm source đúng định dạng, giữ cấu hình driftfile/makestep theo OS, restart **đúng service**, đợi đồng bộ rồi đọc tracking/sources. Đừng thay toàn file chỉ bằng bốn dòng server.

~~~bash
ls -l /etc/chrony.conf /etc/chrony/chrony.conf 2>/dev/null

# Sau khi sửa đúng file trên máy lab, chọn MỘT lệnh:
# sudo systemctl restart chronyd     # Alibaba Cloud Linux/RHEL
# sudo systemctl restart chrony      # Ubuntu/Debian

chronyc tracking
chronyc sources -v
~~~

Không điều chỉnh system clock nhảy nhiều phút/giờ trên production bằng date -s hoặc chronyc makestep khi chưa đánh giá tác động. Bước nhảy thời gian có thể ảnh hưởng token, scheduler, log và giao dịch; cần maintenance window và runbook.

### 4.4. Windows Server: W32Time

~~~powershell
Get-Service W32Time
w32tm /query /status
w32tm /query /source
w32tm /query /peers
Get-TimeZone
~~~

Nếu Source là **Local CMOS Clock** hoặc đồng bộ thất bại, kiểm tra GPO, DNS/network và NTP. Ví dụ cho **Windows Server standalone** không thuộc AD domain, thực hiện khi được phép:

~~~powershell
w32tm /config /manualpeerlist:"ntp.cloud.aliyuncs.com ntp7.cloud.aliyuncs.com ntp8.cloud.aliyuncs.com ntp11.cloud.aliyuncs.com" /syncfromflags:manual /update
Restart-Service W32Time
w32tm /resync
w32tm /query /status
w32tm /query /source
~~~

Máy **domain-joined** thường theo hierarchy giờ của Active Directory, không được tự ghi đè manualpeerlist/GPO. Thay time source của Domain Controller có thể ảnh hưởng Kerberos; cần quy trình AD riêng.

### 4.5. PTP là tùy chọn độ chính xác cao

Alibaba Cloud có **Precision Time Protocol (PTP)** trên instance type/image/Region hỗ trợ, dành cho workload cần độ chính xác cao hơn NTP phần mềm. PTP phải được bật trong ECS và cấu hình driver/chrony bên trong guest OS; đôi khi cần restart instance để chuyển sang hạ tầng hỗ trợ. Ứng dụng web thông thường không cần bật PTP để đổi timezone.

## 5. Quản lý bản vá: kiểm soát rủi ro thay vì cập nhật mù quáng

**Patch management** bao gồm inventory, phát hiện bản vá thiếu, đánh giá mức độ ưu tiên, chọn baseline, triển khai, xác minh và xử lý lỗi. Mục tiêu là giảm thời gian phơi nhiễm lỗ hổng trong khi bảo đảm tính liên tục của dịch vụ.

~~~mermaid
flowchart LR
    A["Inventory OS, packages"] --> B["Scan CVE / missing patches"]
    B --> C["Risk review + patch baseline"]
    C --> D["Backup + canary"]
    D --> E["Install + reboot nếu cần"]
    E --> F{"OS/app/NTP OK?"}
    F -- "Có" --> G["Triển khai từng batch"]
    F -- "Không" --> H["Dừng, điều tra và rollback"]
    G --> A
    H --> C
~~~

### 5.1. Các loại bản vá và mức ưu tiên

| Loại cập nhật | Ví dụ | Điều cần đánh giá |
| --- | --- | --- |
| **Security/CVE** | OpenSSL, OpenSSH, Windows component | Có khai thác thực tế không, Internet exposure |
| **Kernel** | Sửa privilege escalation, crash, driver | Tương thích kernel module và reboot |
| **Runtime/library** | Java/JDK, Nginx, thư viện hệ thống | Test API, dependencies và service restart |
| **Windows cumulative update** | Lỗi Windows Server | Ảnh hưởng IIS/.NET, pending reboot |
| **OS major upgrade** | Đổi distro/release chính | Migration riêng, không xem là patch tuần |

Không quyết định chỉ bằng CVSS: một CVE đang bị khai thác trên ECS có public IP thường cần xử lý sớm hơn lỗ hổng không có đường tấn công trong cấu hình. Các nhóm production, development, staging và bastion host có thể có lịch khác nhau, nhưng đều cần owner và deadline.

### 5.2. Patch baseline là gì?

**Patch baseline** quy định các bản vá được chấp thuận theo hệ điều hành, loại bản vá, mức độ severity và thời gian phê duyệt. Alibaba Cloud OOS Patch Management hỗ trợ default và custom baseline. **Compliant theo baseline không đảm bảo không còn lỗ hổng**, nhất là nếu OS EOL, repository không phát hành advisory hoặc bản vá mới chưa được đưa vào baseline.

| Nhóm máy | Quy ước mẫu | Cách vận hành |
| --- | --- | --- |
| **dev** | Áp dụng security updates sớm | Phát hiện lỗi ứng dụng và library |
| **staging** | Gần giống baseline production | Canary, regression và reboot test |
| **prod** | Chỉ bản vá đã đánh giá | Maintenance window, rolling theo AZ |
| **bastion** | CVE nghiêm trọng được ưu tiên | Emergency change theo rủi ro |
| **lab tạm** | Image mới, bản vá phù hợp | Thu hồi tài nguyên khi hết nhu cầu |

Đây là **quy ước tổ chức**, không phải SLA mặc định của Alibaba Cloud. Với zero-day bị khai thác, có thể cần quy trình emergency patch thay cho lịch cố định.

## 6. Cập nhật Linux theo đúng package manager

### 6.1. Nhận diện distro và repository

| Distro | Công cụ thường dùng | Lưu ý |
| --- | --- | --- |
| Ubuntu / Debian | **APT** | Cần xem dependency, reboot-required |
| Alibaba Cloud Linux 3/4, RHEL 8+, Anolis OS 8, Rocky/AlmaLinux 8+ | **DNF** | Metadata bảo mật phụ thuộc repository |
| Alibaba Cloud Linux 2, RHEL 7, CentOS 7 | **YUM** | Phiên bản cũ có thể EOL |
| SUSE/openSUSE | **Zypper** | Dùng patch source phù hợp |

Không chạy DNF trên máy Ubuntu hoặc APT trên image Alibaba Cloud Linux chỉ vì thấy chúng ở ví dụ khác. Luôn kiểm tra **/etc/os-release**, source package, chính sách repository và network trước khi cập nhật.

### 6.2. Ubuntu/Debian: scan và chuẩn bị

Ví dụ các lệnh kiểm tra trên máy lab được phép:

~~~bash
cat /etc/os-release
uname -r
dpkg -l | grep -E 'linux-image|openssl|openssh-server' | head

# Làm mới metadata repository, chưa nâng tất cả package:
sudo apt update

# Liệt kê package có bản mới:
apt list --upgradable
~~~

Sau khi đã review package, dependency và backup, có thể dùng **sudo apt upgrade** theo maintenance plan. **sudo apt full-upgrade** có thể thay hoặc bỏ package để giải quyết dependency và cần kiểm tra kỹ. **do-release-upgrade** là nâng release hệ điều hành, không phải lệnh patch định kỳ.

Sau đợt update:

~~~bash
if [ -f /var/run/reboot-required ]; then
  echo "OS reports reboot required"
fi
uname -r
systemctl --failed
~~~

File **/var/run/reboot-required** thường có trên Ubuntu/Debian-based systems; không phải cơ chế universal cho mọi Linux.

### 6.3. Alibaba Cloud Linux/RHEL: DNF/YUM

~~~bash
cat /etc/os-release
uname -r
sudo dnf check-update
sudo dnf updateinfo list security
sudo dnf updateinfo info --security
~~~

Lưu ý: **dnf check-update có thể trả exit code 100 khi có cập nhật**, không nhất thiết là lỗi. Các lệnh security advisory chỉ đủ thông tin khi repository cung cấp metadata. Sau khi review và xác nhận baseline, có thể cân nhắc **sudo dnf upgrade --security** hoặc **sudo dnf upgrade** theo yêu cầu ứng dụng. Với hệ thống YUM, sử dụng lệnh tương ứng theo version.

~~~bash
# Sau khi cài và reboot theo kế hoạch:
uname -r
rpm -q openssl openssh-server
systemctl --failed
journalctl -b -p err --no-pager
~~~

Tránh dùng auto-confirm trên toàn bộ production khi chưa biết danh sách package hoặc có snapshot/rollback.

### 6.4. Kernel mới chưa chắc đang chạy

Khi cập nhật package kernel, file kernel mới đã được đặt trên disk nhưng kernel đang chạy có thể vẫn là phiên bản trước. **uname -r** cho biết kernel hiện hành; thông thường cần reboot mới sử dụng phiên bản mới. Khi boot lỗi, cần khôi phục từ snapshot hoặc phương án kernel rollback được distro hỗ trợ.

**Kernel Live Patching (KLP)** của Alibaba Cloud Linux giúp áp dụng **một số** security fix kernel quan trọng mà không reboot, nhưng không bao phủ mọi CVE. Đây là biện pháp giảm gián đoạn tạm thời, **không thay thế kernel upgrade và reboot định kỳ**. Cần kiểm tra tính tương thích với kernel đang dùng và trạng thái patch.

## 7. Windows Server: Windows Update, WSUS và reboot

Theo tài liệu ECS cập nhật **24/06/2026**, Windows public images của Alibaba Cloud có thể dùng **Alibaba Cloud Windows Server Update Services (WSUS)** làm nguồn cập nhật mặc định. Với Windows ECS trong VPC, ví dụ endpoint:

~~~text
Update server:      http://update.cloud.aliyuncs.com
Statistics server:  http://update.cloud.aliyuncs.com
~~~

Đây là **server cập nhật Windows**, không phải NTP. Để kiểm tra chính sách, mở:

**Computer Configuration → Administrative Templates → Windows Components → Windows Update**

và xem các mục **Configure Automatic Updates**, **Specify intranet Microsoft Update service location**, hành vi install và reboot. Một số cấu hình mặc định **thông báo cho admin tải/cài**, không tự áp dụng mọi bản vá. Với máy thuộc AD, chính sách domain có thể ưu tiên hơn cấu hình local.

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, WindowsVersion, OsBuildNumber
Get-Service wuauserv
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 20
gpresult /r
w32tm /query /status
~~~

**Get-HotFix không liệt kê mọi loại update/driver**; đối chiếu Windows Update history, Event Viewer, build number và kết quả quét từ OOS.

Quy trình: Scan → review Windows cumulative/security updates → snapshot/backup → đặt maintenance window → drain backend khỏi ALB nếu có → install → reboot khi cần → kiểm tra Windows Services/IIS/.NET/application → đưa backend trở lại. Không reboot đồng loạt mọi Windows ECS serving production traffic.

## 8. Cloud Assistant và OOS Patch Management

### 8.1. Cloud Assistant là gì?

**Cloud Assistant** chạy lệnh Shell, PowerShell, Bat và một số tác vụ vận hành trên ECS từ console/API, không cần đăng nhập trực tiếp qua SSH/RDP từng máy. Theo tài liệu cập nhật **21/09/2026**, công cụ hỗ trợ batch operations, command templates, gửi file, kiểm tra trạng thái tiến trình, cài đặt phần mềm và patch.

Điều kiện:

1. **Cloud Assistant agent** đang chạy, online và tương thích OS. Public images thường được cài sẵn, custom image phải xác minh.
2. Người chạy có quyền RAM thực hiện đúng action trên instance/Region/resource group phù hợp.
3. Script được review vì có thể chạy với đặc quyền cao và thay đổi OS.
4. Batch size và concurrency được giới hạn; xem **kết quả từng ECS** thay vì suy từ một execution chung.

Ví dụ kiểm kê không thay đổi OS:

~~~bash
# Cloud Assistant Linux command
cat /etc/os-release
uname -r
chronyc tracking
systemctl --failed
~~~

~~~powershell
# Cloud Assistant Windows PowerShell command
Get-ComputerInfo | Select-Object WindowsProductName, OsBuildNumber
w32tm /query /status
Get-Service W32Time, wuauserv
~~~

### 8.2. OOS Patch Management: Scan, Install, Scheduled Fix

**CloudOps Orchestration Service (OOS) Patch Management** hỗ trợ default/custom patch baseline để scan/cài bản vá trên các dòng Linux/Windows được hỗ trợ. Kiểm tra danh sách OS version/Region mới nhất trước khi bật chính sách.

| Chế độ | Tác dụng | Rủi ro/cần xác minh |
| --- | --- | --- |
| **Scan** | Liệt kê missing patches, compliance | Repository và baseline có đầy đủ không? |
| **Install without reboot** | Cài patch, không tự reboot | Kernel/service có cần restart sau đó? |
| **Install and reboot if needed** | Tự reboot khi bản vá yêu cầu | Maintenance window và số backend còn Healthy? |
| **Fix Now** | Thực hiện ngay trên target | Emergency change hoặc lab đã chuẩn bị |
| **Scheduled Fix / Quick Setup** | Tác vụ theo lịch, có thể định kỳ | Cron/timezone, đối tượng và batch scope |

**Cảnh báo:** Trong hướng dẫn OOS, chọn **RebootIfNeed** có thể khiến instance tự reboot nếu patch yêu cầu. Tùy chọn tạo **system disk snapshot** trong một số luồng Quick Setup có thể **tắt mặc định**. Phải chủ động chọn chính sách backup thay vì mặc định hệ thống tự chụp snapshot.

### 8.3. Quy trình OOS triển khai có kiểm soát

1. Vào OOS console: **Server Management → Patch Management** hoặc **Quick Setup → Patch Management**.
2. Chọn account, Region, Resource Group/tag và ECS target; kiểm tra Cloud Assistant online.
3. Chọn baseline phù hợp với distro và chính sách bảo mật.
4. Chạy **Scan-only**, đọc báo cáo và phân loại patch theo rủi ro/khả năng khai thác.
5. Chọn canary/staging, chạy regression test ứng dụng và khả năng reboot.
6. Tạo snapshot/backup và kiểm tra khả năng khôi phục.
7. Lên lịch ngoài giờ cao điểm; phân nhóm theo AZ/ứng dụng để không mất toàn bộ backend.
8. Chọn reboot policy rõ ràng, giới hạn concurrent patching.
9. Theo dõi execution output từng máy, xử lý failed instances.
10. Kiểm tra lại OS/kernel/build, NTP, app, network, ALB health và compliance; ghi exception.

**Tự động hóa không loại bỏ trách nhiệm kỹ thuật.** Patch vẫn có thể làm xung đột driver/kernel, repository có thể tạm lỗi, snapshot có thể không chứa dữ liệu giao dịch chưa ghi xuống disk, và hàng trăm máy reboot cùng lúc có thể gây outage.

## 9. Snapshot, backup và rollback an toàn

Alibaba Cloud ECS hỗ trợ snapshot system disk/data disk. Theo tài liệu cập nhật **29/10/2026**, snapshot mặc định thường **crash-consistent**: phản ánh dữ liệu đã ghi xuống disk tại thời điểm tạo, không bảo đảm state trong memory hoặc toàn bộ transaction ứng dụng đã đồng bộ.

| Cơ chế | Phạm vi bảo vệ | Không nên giả định |
| --- | --- | --- |
| **System disk snapshot** | OS và dữ liệu trên system disk | Không tự sao lưu data disk hoặc RDS |
| **Data disk snapshot** | Dữ liệu đã ghi trên data disk | Không mặc nhiên transaction-consistent |
| **Application-consistent backup** | Dữ liệu đã flush/quiesce theo ứng dụng | Cần phối hợp workload và kiểm thử restore |
| **RDS backup** | Database theo khả năng và chính sách RDS | Không thay snapshot OS |
| **Golden image** | OS/package baseline để tạo ECS mới | Không backup dữ liệu đang phát sinh |
| **IaC/configuration repo** | Có thể tái lập cấu hình | Không chứa dữ liệu giao dịch nếu không có backup riêng |

### 9.1. Trước thay đổi quan trọng

- Xác nhận backup/snapshot hoàn thành; system disk và data disk/RDS được bảo vệ đúng phạm vi.
- Ghi lại instance ID, image, OS version/kernel/build, package list, release ID ứng dụng, NTP source, service config.
- Kiểm thử khả năng restore, quyền truy cập console/serial console và thời gian phục hồi mong đợi.
- Định nghĩa tiêu chí dừng rollout: backend không boot, 5xx tăng, health check lỗi, network/time sync bất thường.
- Chuẩn bị rollback application **riêng** với rollback kernel/system disk và kế hoạch bảo vệ dữ liệu mới.

### 9.2. Khi patch thất bại

1. Dừng patch các instance tiếp theo.
2. Xác định lỗi ở application, package, kernel, network, agent hay hệ thống dữ liệu.
3. Nếu lỗi package/app, cân nhắc rollback version hoặc config theo quy trình.
4. Nếu instance không boot, dùng công cụ phục hồi/snapshot/OS rollback theo hỗ trợ của ECS.
5. Trước khi rollback disk, đánh giá dữ liệu phát sinh sau thời điểm snapshot: **khôi phục snapshot cũ có thể làm mất các thay đổi đó**.
6. Sau rollback, xác minh OS, NTP, agent, network, mount, ALB health và trạng thái dữ liệu.

Đừng tự động rollback disk chứa dữ liệu nghiệp vụ đang ghi khi chưa thống nhất với owner dữ liệu. Snapshot và backup có chi phí lưu trữ; đặt retention và kiểm tra restore định kỳ.

## 10. Tình huống thực tế: rolling patch hai ECS chạy Spring Boot

Giả sử:

- VPC **10.64.0.0/16**, hai vSwitch thuộc hai AZ.
- **ECS-A 10.64.16.10:8080**, **ECS-B 10.64.17.10:8080**.
- ALB HTTPS 443 phân phối request vào server group hai ECS.
- RDS lưu dữ liệu, OSS lưu file, CloudMonitor/SLS giám sát.

~~~mermaid
flowchart TB
    CLIENT["Client"] --> ALB["ALB HTTPS"]
    ALB --> A["ECS-A: Java + chrony + baseline"]
    ALB --> B["ECS-B: Java + chrony + baseline"]
    A --> DB["ApsaraDB RDS"]
    B --> DB
    A --> OSS["OSS"]
    B --> OSS
    OOS["OOS Patch Management"] -. "Patch từng batch" .-> A
    OOS -. "Patch từng batch" .-> B
    MON["CloudMonitor / SLS"] -. "Metrics/logs" .-> A
    MON -. "Metrics/logs" .-> B
~~~

### 10.1. Cách triển khai

~~~mermaid
flowchart LR
    START["Scan + canary PASS"] --> BACKUP["Snapshot/backup"]
    BACKUP --> DRAINA["Drain ECS-A khỏi ALB"]
    DRAINA --> PATCHA["Patch + reboot ECS-A"]
    PATCHA --> CHECKA{"ECS-A Healthy?"}
    CHECKA -- "Không" --> STOP["Dừng rollout + rollback"]
    CHECKA -- "Có" --> ADDA["Cho ECS-A nhận traffic"]
    ADDA --> DRAINB["Drain ECS-B"]
    DRAINB --> PATCHB["Patch + reboot ECS-B"]
    PATCHB --> CHECKB{"App/NTP/metrics OK?"}
    CHECKB -- "Không" --> STOP
    CHECKB -- "Có" --> DONE["Hoàn tất patch compliance"]
~~~

**Điều kiện then chốt:** Một ECS còn lại phải đủ capacity nhận toàn bộ traffic trong lúc máy kia maintenance. Health check và connection draining của ALB phải được kiểm thử. Nếu dependency như RDS bị lỗi, rolling patch không tự giải quyết điểm lỗi đó.

### 10.2. Sau mỗi đợt patch phải kiểm chứng

| Hạng mục | Cách kiểm tra |
| --- | --- |
| **OS/kernel mới** | uname -r, package version hoặc Windows build |
| **Time sync** | chronyc tracking, w32tm /query /status |
| **Application startup** | systemctl/Get-Service, HTTP readiness |
| **ALB backend** | Healthy sau khi restart, request thực thành công |
| **Tài nguyên phụ thuộc** | Kết nối RDS, OSS, SLS và mạng private |
| **Hiệu năng** | 5xx, latency p95/p99, CPU/RAM/disk, network |
| **Bảo mật** | SG/firewall, SSH/RDP, agent, audit |
| **Compliance** | OOS scan lại và lưu execution result |

## 11. Giám sát, báo cáo tuân thủ và chi phí

| Dữ liệu | Nguồn | Mục tiêu |
| --- | --- | --- |
| OS/kernel/build, image date | Cloud Assistant, ECS inventory | OS EOL và phiên bản sai lệch |
| Clock offset/time source | chronyc, w32tm | Cảnh báo drift |
| CVE/missing patches | OOS, Security Center | Ưu tiên xử lý |
| Reboot pending | OS tools, Windows Update history | Xây maintenance window |
| Agent status | Cloud Assistant | Tìm máy không quản trị tự động được |
| Patch execution output | OOS/Cloud Assistant | Điều tra lỗi batch |
| Disk available | CloudMonitor/OS | Tránh update thất bại vì thiếu dung lượng |
| Snapshot age / restore | ECS snapshot, RDS backup | Đảm bảo khả năng khôi phục |
| App 5xx/latency | ALB, SLS, CloudMonitor | Chứng minh hệ thống phục vụ thật |
| Change audit | ActionTrail, ticket, OS log | Quy trách nhiệm thay đổi |

Ví dụ có 100 ECS trong phạm vi baseline và 92 ECS compliant:

\[
\text{Patch compliance}=\frac{92}{100}\times100\%=92\%
\]

Tỷ lệ 92% chưa đủ để đánh giá an toàn: cần biết 8 ECS chưa đạt có public exposure, dữ liệu nhạy cảm hoặc CVE đang bị khai thác không. Theo dõi thêm số máy EOL, tỷ lệ time sync pass, thời gian khắc phục critical CVE, số lần patch/reboot thất bại và số incident do cập nhật.

Dùng tag **project, environment, owner, costcenter** để phân loại ECS, backup và chi phí. Snapshot lưu trữ, máy canary bổ sung, log retention và thời gian ECS Running đều có thể phát sinh chi phí; chỉ giữ tài nguyên cần thiết theo chính sách.

## 12. Chẩn đoán lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Kiểm tra ban đầu |
| --- | --- | --- |
| JWT/TLS bị từ chối bất thường | Clock skew | chronyc tracking, w32tm /query /status |
| chronyd active nhưng chưa sync | NTP không reachable | chronyc sources -v, DNS/UDP 123 |
| W32Time Source = Local CMOS Clock | Nguồn thời gian/GPO lỗi | w32tm /query /peers, network |
| Sau đổi timezone cron chạy khác giờ | Job dùng local time | timedatectl, crontab/timer |
| Cloud-init không chạy User Data | Custom image thiếu agent/datasource | cloud-init status/log |
| APT không update | Repository/EOL, DNS, proxy | apt update output |
| DNF trả exit code 100 | Có update khả dụng | dnf check-update output |
| OOS không scan ECS | Agent offline/RAM thiếu quyền | Cloud Assistant/OOS result |
| Kernel mới nhưng uname -r cũ | Chưa reboot hoặc kernel boot cũ | boot config, reboot plan |
| Windows không lấy patch | WSUS/GPO/service/network | Windows Update, wuauserv |
| ECS không boot sau patch | Kernel/driver/module lỗi | Console log, snapshot/recovery |
| App không lên sau reboot | Service chưa enable, dependency lỗi | systemctl, Event Viewer |
| Hai ECS cùng down khi patch | Reboot đồng thời | OOS schedule, ALB health |
| Rollback gây mất file mới | Snapshot có trước thời điểm ghi | Data disk/RDS backup |
| OS đã patched nhưng lộ SSH/RDP | SG/firewall/account chưa harden | Exposure/port và identity audit |

Nguyên tắc xử lý: **thu thập dữ liệu trước khi sửa**, so sánh một instance lỗi với một instance khỏe cùng image/baseline, đọc logs/repository/route/agent, rồi thử phương án có khả năng rollback. Không tắt firewall hoặc chạy lệnh sửa quyền đại trà chỉ để giảm lỗi tạm thời.

## 13. Bài thực hành: chuẩn hóa OS và patch một nhóm ECS

**Bối cảnh:** Team commerce có hai ECS chạy ứng dụng Spring Boot sau ALB. Một máy dùng Alibaba Cloud Linux 3, một máy dùng Ubuntu LTS trong môi trường lab. Nhóm cần đo giờ, kiểm tra bản vá và thiết kế bảo trì không làm mất dịch vụ.

### Nhiệm vụ A – Inventory và đồng bộ thời gian

Trên Linux ECS lab được phép:

~~~bash
cat /etc/os-release
uname -r
hostnamectl
timedatectl status
chronyc tracking
chronyc sources -v
ss -lntup
df -h
systemctl --failed
~~~

Trên Windows ECS lab nếu có:

~~~powershell
Get-ComputerInfo | Select-Object WindowsProductName, OsBuildNumber, TimeZone
Get-Service W32Time, wuauserv
w32tm /query /status
w32tm /query /source
Get-HotFix | Sort-Object InstalledOn -Descending | Select-Object -First 10
~~~

Tạo bảng:

| Trường | Giá trị cần ghi |
| --- | --- |
| ECS ID/Region/AZ/owner | Từ ECS console và tag |
| OS/version/kernel/build | Từ guest OS |
| Clock source/offset/timezone | chronyc hoặc w32tm |
| Cloud Assistant status | Online/offline |
| Missing patches | OOS Scan report |
| Backup/snapshot | ID và thời điểm |
| App health | ALB Healthy, HTTP readiness |

### Nhiệm vụ B – Kiểm tra NTP

1. Xác định distro, chrony hoặc ntpd và NTP source hiện hành.
2. Kiểm tra offset và trạng thái nguồn, không chỉ service active.
3. Nếu máy lab chưa chuẩn, cập nhật nhiều NTP domains nội bộ và restart đúng service.
4. So sánh offset/Leap status trước và sau. Trên Windows standalone, kiểm tra W32Time.
5. Giải thích tại sao đổi timezone thành Asia/Ho_Chi_Minh không sửa clock skew.

**Không cố tạo độ lệch thời gian lớn trên production**. Nếu muốn thử lỗi JWT, dùng dữ liệu mô phỏng hoặc lab cô lập.

### Nhiệm vụ C – Scan và lập lịch patch

1. Xem Cloud Assistant agent trong ECS console.
2. Vào OOS Patch Management và thực hiện **Scan-only** trên các ECS lab.
3. Ghi patch baseline, missing packages, severity và reboot requirement.
4. Chuẩn bị snapshot system/data disk và backup ứng dụng/dữ liệu theo thực tế.
5. Thiết kế thứ tự **lab → staging → canary → ECS-A → ECS-B**.
6. Nếu được phép cài bản vá, thực hiện trong môi trường lab, kiểm tra OS/kernel, NTP, service và ALB health sau reboot.
7. Ghi execution ID, trạng thái từng máy và cách rollback khi fail.

### Nhiệm vụ D – Phân tích tình huống

| Tình huống | Câu hỏi quan trọng | Kết quả cần nêu |
| --- | --- | --- |
| chronyd active nhưng lệch 5 phút | Có nguồn NTP hợp lệ không? | Kiểm tra sources, route, UDP 123 |
| Custom image không chạy User Data | cloud-init/datasource có tương thích? | Xem version, log và cấu hình |
| Windows Update không tải patch | GPO/WSUS có đúng? | Kiểm tra update service và endpoint |
| Kernel upgrade xong ứng dụng không khởi động | Driver, service hay network lỗi? | Dừng rollout, recovery/rollback |
| OOS bật RebootIfNeed cho cả hai ECS | Có còn backend nhận traffic? | Chia batch, dùng ALB draining |
| Snapshot OS có nhưng file nằm ở data disk | Backup đã bao gồm dữ liệu đó? | Backup data disk riêng |
| Thay UTC sang UTC+7 | System clock offset thay đổi? | Không, chỉ cách hiển thị/schedule |

**Tiêu chí hoàn thành:** Có inventory, bằng chứng giờ đồng bộ, danh sách patch theo baseline, kế hoạch snapshot/rollback, rolling deployment, monitoring và owner. Không cần tạo outage hoặc phát sinh phí cloud thật nếu không có quyền/môi trường.

## 14. Câu hỏi tự kiểm tra

**1. Alibaba Cloud có tự cập nhật mọi package bên trong ECS không?** Không. Khách hàng quản trị guest OS hoặc cấu hình công cụ tự động theo chính sách.

**2. cloud-init khác Cloud Assistant thế nào?** cloud-init khởi tạo Linux từ metadata/User Data; Cloud Assistant thực thi tác vụ quản trị trên ECS từ console/API.

**3. Đổi timezone có sửa NTP offset không?** Không. Timezone chỉ đổi cách biểu diễn local time.

**4. Nên dùng bao nhiêu nguồn NTP?** Nên có nhiều nguồn đáng tin cậy và ưu tiên endpoint nội bộ Alibaba Cloud trên ECS.

**5. Có nên chạy chronyd và ntpd đồng thời?** Không, tránh hai daemon cùng chỉnh đồng hồ.

**6. Kernel đã cập nhật mà uname -r vẫn cũ?** Kernel mới chưa được boot; thường phải reboot.

**7. Kernel Live Patching thay được mọi reboot?** Không; chỉ áp dụng những bản vá và kernel được hỗ trợ.

**8. OOS có thể tự reboot ECS?** Có nếu bật RebootIfNeed khi patch yêu cầu restart.

**9. Snapshot system disk có bảo vệ RDS/data disk không?** Không; cần backup đúng từng nguồn dữ liệu.

**10. Vì sao patch ECS sau ALB theo lượt?** Để còn backend đủ capacity xử lý request trong lúc máy kia reboot.

**11. OOS compliant có nghĩa không còn CVE?** Không; kết quả theo baseline/repository, cần xem OS EOL và scan khác.

**12. Windows ECS lấy patch từ WSUS thay vì Microsoft là lỗi?** Không nhất thiết; Alibaba Cloud có cấu hình WSUS mặc định cho nhiều Windows public images.

## 15. Thuật ngữ cần nhớ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **ECS** | Elastic Compute Service, máy chủ ảo Alibaba Cloud |
| **Guest OS** | Hệ điều hành bên trong instance |
| **Public/custom/golden image** | Image công khai/tự tạo/chuẩn hóa |
| **cloud-init** | Công cụ khởi tạo Linux từ metadata/User Data |
| **Vminit** | Công cụ khởi tạo Windows ECS |
| **Cloud Assistant** | Agent và dịch vụ quản trị ECS bằng command |
| **OOS** | CloudOps Orchestration Service |
| **Patch baseline** | Quy tắc phê duyệt/chọn bản vá |
| **NTP** | Network Time Protocol |
| **Chrony** | Dịch vụ đồng bộ thời gian Linux |
| **W32Time** | Dịch vụ đồng bộ thời gian Windows |
| **PTP** | Precision Time Protocol |
| **UTC / timezone** | Giờ chuẩn quốc tế / cách hiển thị địa phương |
| **Clock skew** | Sai lệch giữa system clock và nguồn tham chiếu |
| **KLP** | Kernel Live Patching |
| **Snapshot** | Bản sao disk tại một thời điểm |
| **Crash-consistent** | Snapshot dữ liệu đã ghi xuống disk, không hẳn transaction-consistent |
| **Canary/rolling update** | Triển khai thử trên ít máy/cập nhật từng đợt |
| **EOL** | End of Life, hết vòng đời hỗ trợ |

## Tài liệu tham khảo chính thức

Các nguồn Alibaba Cloud bên dưới được đối chiếu với tài liệu cập nhật **trong năm 2026**. Khi thực hành cần kiểm tra lại Region, distro/image version, instance type và giới hạn hiện hành:

1. [ECS – Best practices for ECS instance security](https://www.alibabacloud.com/help/en/ecs/user-guide/best-security-practices).
2. [ECS – Initialization tools: cloud-init and Vminit](https://www.alibabacloud.com/help/en/ecs/user-guide/manage-the-instance-initialization-configuration).
3. [ECS – Initialize an instance using User Data](https://www.alibabacloud.com/help/en/ecs/user-guide/customize-the-initialization-configuration-for-an-instance).
4. [ECS – Install cloud-init](https://www.alibabacloud.com/help/en/ecs/user-guide/install-cloud-init).
5. [ECS – NTP servers and clock synchronization](https://www.alibabacloud.com/help/en/ecs/user-guide/alibaba-cloud-ntp-server).
6. [ECS – Linux time and time zones](https://www.alibabacloud.com/help/en/ecs/linux-time-and-time-zones).
7. [ECS – Enable PTP clock synchronization](https://www.alibabacloud.com/help/en/ecs/user-guide/ptp-clock-synchronization).
8. [ECS – Cloud Assistant overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-10).
9. [ECS – Install Cloud Assistant agent](https://www.alibabacloud.com/help/en/ecs/user-guide/install-the-cloud-assistant-agent).
10. [ECS – Update patches to improve security](https://www.alibabacloud.com/help/en/ecs/user-guide/update-patches-to-improve-ecs-system-security).
11. [OOS – Patch Management overview](https://www.alibabacloud.com/help/en/oos/getting-started/patch-manager/).
12. [OOS – How Patch Manager works](https://www.alibabacloud.com/help/en/oos/getting-started/how-a-patch-manager-works).
13. [OOS – Scheduled Fix](https://www.alibabacloud.com/help/en/oos/getting-started/scheduled-fix).
14. [OOS – Quick Setup Patch Management](https://www.alibabacloud.com/help/en/oos/getting-started/patch-management).
15. [ECS – Windows automatic updates / WSUS](https://www.alibabacloud.com/help/en/ecs/user-guide/parameters-for-automatic-update-for-windows-instances).
16. [ECS – Upgrade Linux kernel](https://www.alibabacloud.com/help/en/ecs/user-guide/upgrade-the-linux-instance-kernel).
17. [Alibaba Cloud Linux – Kernel Live Patching](https://www.alibabacloud.com/help/en/alinux/user-guide/overview-of-the-kernel-live-patching-feature).
18. [ECS – Create a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot).
19. [ECS – Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview).
20. [ECS – Replace operating system](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-operating-system-of-an-instance).

**Ghi nhớ:** ECS Running chưa đủ để khẳng định production readiness. Hãy chuẩn hóa **image và guest OS**, bảo vệ tài khoản/network, **xác minh NTP thực sự đồng bộ**, triển khai **security patch theo baseline và batch có kiểm soát**, chuẩn bị **backup/rollback**, rồi theo dõi application health, logs và chi phí suốt vòng đời.
