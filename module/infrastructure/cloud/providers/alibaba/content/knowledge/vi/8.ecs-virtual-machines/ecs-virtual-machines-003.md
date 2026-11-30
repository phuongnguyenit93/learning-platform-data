# Lựa chọn image công khai, image tùy chỉnh và image dùng chung trong Alibaba Cloud ECS

## 1. Bài toán và mục tiêu học tập

Một đội phát triển cần triển khai ứng dụng Orders trên Alibaba Cloud. Ở môi trường thử nghiệm, một máy ECS khởi tạo bằng Ubuntu mới nhất có thể đủ. Khi chuyển lên Production, doanh nghiệp muốn hàng chục máy có cùng hệ điều hành, agent giám sát, cấu hình bảo mật, phiên bản runtime và khả năng khôi phục. Đội khác lại cần sử dụng đúng cấu hình hệ thống đã được nhóm Platform kiểm duyệt nhưng triển khai trong **tài khoản Alibaba Cloud riêng**.

Ba nhu cầu này dẫn đến ba kiểu **ECS image** thường gặp:

- **Public image (image công khai):** image hệ điều hành do Alibaba Cloud cung cấp, phù hợp khi cần hệ điều hành tin cậy để bắt đầu cấu hình.
- **Custom image (image tùy chỉnh):** image do tổ chức tạo hoặc nhập, dùng để tái tạo môi trường đã được chuẩn hóa.
- **Shared image (image dùng chung):** custom image từ tài khoản Alibaba Cloud khác được chia sẻ cho tài khoản của mình; thích hợp phân phối image chuẩn giữa các tài khoản.

Trong chương **Máy chủ ảo ECS** của module **CLOUD_PROVIDERS_ALIBABA**, lựa chọn image là bước nền cho việc vận hành ECS cùng VPC, OSS, RAM, database, container, serverless và hệ thống sự kiện. Một image phù hợp giúp tạo máy nhanh, đồng nhất và giảm lỗi cấu hình, nhưng vẫn cần quản lý cập nhật OS, phân quyền, bảo vệ dữ liệu, giám sát và chi phí.

Sau bài học, người học có thể:

1. Phân biệt nguồn gốc, quyền sở hữu, trách nhiệm hỗ trợ, giới hạn và chi phí của public, custom và shared image.
2. Chọn image dựa trên hệ điều hành, vòng đời hỗ trợ, kiến trúc CPU, boot mode, driver, Region, disk, bản quyền và yêu cầu bảo mật.
3. Xây dựng quy trình tạo **golden image** từ ECS chuẩn, loại bỏ thông tin nhạy cảm, kiểm tra và quản lý phiên bản.
4. Chia sẻ image an toàn giữa các tài khoản, hiểu quan hệ giữa quyền chia sẻ và thao tác sao chép sang Region khác.
5. Kiểm thử image bằng ECS mới trước khi đưa vào Auto Scaling hoặc hệ thống Production.
6. Thiết kế cách cập nhật, thu hồi, rollback và theo dõi chi phí image/snapshot qua nhiều môi trường.

## 2. ECS image là gì, chứa gì và không chứa gì?

**Image** là mẫu khởi tạo hệ điều hành và trạng thái đĩa cho ECS. Khi tạo ECS, dịch vụ dùng image được chọn để dựng system disk và các data disk có trong image theo cấu hình hỗ trợ. Image có thể bao gồm OS, package, thư viện, ứng dụng, cấu hình và dữ liệu trên các đĩa được lấy làm nguồn.

```text
Image được chọn
  |
  +-- Hệ điều hành / kernel / driver
  +-- Nội dung system disk
  +-- Data disk snapshot (nếu image có kèm)
  +-- Runtime / package / agent đã cài
  +-- Cấu hình và file có trong ảnh đĩa
  |
  v
Tạo ECS mới trong một Region
  |
  +-- Instance ID mới
  +-- VPC / vSwitch / private IP theo lần tạo mới
  +-- Security Group / RAM Role / key pair theo cấu hình tạo ECS
  +-- System disk / data disk từ image
```

Image **không phải bản sao hoàn chỉnh của tài nguyên cloud xung quanh ECS**. Việc tạo ECS từ image không tự sao chép VPC, vSwitch, security group, public IP/EIP, RAM Role, DNS record, ALB target, quy tắc Auto Scaling hay cấu hình RDS/OSS. Máy mới thường có instance ID, network interface và địa chỉ IP mới. Các bí mật, token hoặc tên máy cố định nằm trong filesystem của image **có thể bị sao chép** nếu không được làm sạch.

### 2.1. Image khác snapshot và backup ra sao?

| Khái niệm | Vai trò | Dùng khi |
| --- | --- | --- |
| **ECS image** | Mẫu boot để tạo ECS mới, có thông tin OS và snapshot liên quan | Nhân bản môi trường hoặc khởi tạo máy theo chuẩn |
| **Disk snapshot** | Bản chụp dữ liệu đĩa tại một thời điểm | Khôi phục đĩa hoặc làm nguồn tạo image |
| **Backup ứng dụng/database** | Dữ liệu nghiệp vụ, log giao dịch, backup nhất quán | Khôi phục đúng dữ liệu và mục tiêu RPO/RTO |
| **Infrastructure as Code** | Mô tả tài nguyên cloud, mạng, quyền, ECS, ALB | Tái tạo hạ tầng xung quanh image |
| **User data/cloud-init** | Tùy biến máy lúc khởi động theo từng môi trường | Nạp thông số, đăng ký agent, cấu hình hostname hoặc service |

Image lưu snapshot của đĩa liên quan, nhưng **không thay thế backup database đang chạy**. Chụp image từ ECS có DB đang ghi dữ liệu có thể chỉ đạt tính nhất quán ở mức đĩa theo thời điểm và không bảo đảm khôi phục giao dịch ở mức ứng dụng. Với workload lưu trạng thái, phải xác định cơ chế quiesce/stop, backup và phục hồi riêng.

## 3. So sánh ba loại image chính

| Tiêu chí | Public image | Custom image | Shared image |
| --- | --- | --- | --- |
| Nguồn gốc | Alibaba Cloud phát hành các bản OS được cung cấp chính thức | Tài khoản của mình tạo từ ECS/snapshot, import từ nguồn ngoài hoặc quy trình image build | Một tài khoản Alibaba Cloud khác chia sẻ custom image |
| Mục đích | Khởi tạo OS sạch để cài ứng dụng | Chuẩn hóa OS, phần mềm, cấu hình và tái sử dụng | Dùng chung baseline giữa tài khoản/đơn vị |
| Quyền quản lý nội dung | Người dùng không sửa bản public image gốc | Chủ sở hữu quản lý phiên bản, chia sẻ, copy, xóa theo quyền | Bên nhận không thể sửa/xóa image gốc của chủ sở hữu |
| Phân phối theo Region | Chọn image public có sẵn trong Region | Image tạo ra ở một Region; muốn dùng nơi khác phải copy | Chia sẻ trực tiếp cho tài khoản trong cùng Region; cross-Region cần bước copy |
| Cập nhật | Alibaba Cloud có thể phát hành bản OS public image mới | Chủ sở hữu xây dựng và phát hành phiên bản mới | Chủ sở hữu cập nhật và phân phối; bên nhận phải biết version mình dùng |
| Bảo mật | Nguồn public chính thức và kiểm tra OS, nhưng chủ máy vẫn phải vá OS | Phụ thuộc quá trình build, hardening, scan, làm sạch secret | Phải thẩm định nguồn, nội dung và người chia sẻ |
| Hỗ trợ | Tùy OS/vendor/vòng đời hỗ trợ; Alibaba Cloud Linux có hỗ trợ trực tiếp | Tùy nguồn OS và software được cài; custom image không làm tăng phạm vi hỗ trợ mặc định | Alibaba Cloud không bảo đảm tính toàn vẹn/bảo mật của shared image; bên nhận cần làm việc với chủ image |
| Chi phí | ECS, disk, network và có thể có phí license OS | Snapshot lưu trữ, phí license kế thừa nếu image từ bản thương mại và chi phí máy build | Chia sẻ thường không tính phí, nhưng ECS dùng image trả phí vẫn chịu phí sử dụng image/license |
| Trường hợp điển hình | Lab, proof of concept, server có cấu hình đơn giản | Golden image Production, Auto Scaling, môi trường thống nhất | Platform account cấp image chuẩn cho Dev và Prod accounts |

**Không nhầm với hai loại khác:** ECS còn có **Marketplace image** do Alibaba Cloud hoặc nhà cung cấp phần mềm phát hành kèm ứng dụng/license, và **Community image** do cộng đồng công bố. Hai loại đó có chuỗi cung ứng, quyền sử dụng, điều khoản và rủi ro riêng; chúng không phải là ba lựa chọn chính của bài này. Image **Public** chính thức của ECS cũng khác image *Community* được công bố rộng rãi.

## 4. Khi nào chọn public image?

### 4.1. Đặc điểm và ví dụ

Public image do Alibaba Cloud công bố cho ECS, gồm **Alibaba Cloud Linux**, các bản Linux phổ biến và Windows Server; danh mục khả dụng phụ thuộc Region, kiến trúc máy và vòng đời OS. Public image phù hợp khi cần hệ điều hành mới, cài đặt phần mềm ở bước provisioning hoặc muốn tuân theo baseline upstream gần nhất.

Ví dụ:

- Nhóm Java chọn public image **Alibaba Cloud Linux** được hỗ trợ, sau đó cài JDK, agent monitoring và ứng dụng bằng automation.
- Nhóm .NET Framework trên Windows chọn Windows Server public image phù hợp với ứng dụng và license.
- Đội thử nghiệm Linux cần Ubuntu hoặc Debian bản còn hỗ trợ, chọn bản có sẵn trong Region thay vì bắt đầu bằng một image tùy chỉnh đã cũ.

**Public image không mặc định miễn phí.** Theo quy tắc tính phí của ECS, một số hệ điều hành thương mại như Windows Server, Red Hat Enterprise Linux và SUSE Linux Enterprise Server có phí license tùy Region và bản phát hành. Tổng phí ECS còn phụ thuộc loại instance, EBS/cloud disk, Internet traffic và các tài nguyên xung quanh.

### 4.2. Những điều phải kiểm tra

1. **Vòng đời hệ điều hành:** OS còn nhận bản vá, kernel và driver được hỗ trợ không? Tránh bản đã **End of Life (EOL)** khi không có kế hoạch xử lý rủi ro.
2. **Tương thích ứng dụng:** JDK/.NET, libc, package manager, agent backup/monitoring, yêu cầu kernel và thư viện.
3. **Tương thích phần cứng ảo:** x86_64 so với ARM/Yitian, AMD/Intel, instance generation, UEFI/BIOS và yêu cầu NVMe của instance type.
4. **Đặc tính vận hành:** cloud-init, init/service manager, guest agents, SSH/RDP, cấu hình timezone và chứng chỉ hệ thống.
5. **Bản quyền và hỗ trợ:** OS thương mại có cách tính license và kênh hỗ trợ nào, image nào còn được nhà cung cấp bảo trì.
6. **Image version:** image public có thể được Alibaba Cloud cập nhật; cần pin Image ID/version đã kiểm thử trong Production để tránh thay OS không chủ ý khi tái tạo máy.

Không chọn OS chỉ theo tên. Chẳng hạn một public image phù hợp với instance x86 có thể không chạy trên instance ARM; một máy yêu cầu UEFI/NVMe có thể không liệt kê image cũ không đáp ứng boot mode/driver. Khi không tìm thấy image trong bước tạo ECS, hãy kiểm tra **Region và instance type** trước khi kết luận image đã bị xóa.

### 4.3. Trách nhiệm cập nhật của người sử dụng

Việc Alibaba Cloud phát hành public image mới **không tự cập nhật** các ECS đang chạy từ image cũ. Người vận hành phải xây dựng quy trình quản lý bản vá, kiểm soát cấu hình, quyền RAM, Security Group, logging và backup. Image công khai là điểm khởi đầu có nguồn gốc đáng tin cậy; hệ thống Production vẫn cần hardening và giám sát.

## 5. Khi nào chọn custom image?

**Custom image** phù hợp khi cần nhiều ECS có cùng trạng thái OS và phần mềm, giảm thời gian cấu hình lúc boot hoặc kiểm soát chính xác baseline vận hành.

Ví dụ các lớp cấu hình một golden image:

```text
Public Image (OS baseline)
          |
          v
Temporary Build ECS
  ├── Update packages, security patches
  ├── Install runtime JDK / agent monitoring
  ├── Apply OS hardening, configure audit
  ├── Verify cloud-init / boot / network behavior
  ├── Security scan, remove secrets, generalize machine
          |
          v
Custom Image: orders-base-v2026-11-29
          |
          +-- ECS Dev / QA
          +-- ECS Prod / Auto Scaling
          +-- Cross-region copy when needed
```

### 5.1. Các đường tạo custom image

Alibaba Cloud ECS hỗ trợ các cách thông dụng:

| Nguồn | Cách tạo | Phù hợp với | Rủi ro cần chú ý |
| --- | --- | --- | --- |
| ECS instance hiện có | **Create Custom Image** từ instance; hệ thống tạo snapshot các cloud disk liên quan | Nhân bản máy chuẩn hoặc môi trường đã cấu hình | Máy có dữ liệu/token/hostname riêng; ảnh hưởng của dữ liệu chưa flush |
| System disk snapshot | Tạo image từ snapshot system disk, có thể kèm snapshot data disk theo hỗ trợ | Khôi phục baseline hoặc xây image từ một thời điểm | Snapshot phải hợp lệ, đúng nguồn và Region; tính nhất quán app |
| Imported image | Import từ môi trường on-prem/cloud khác theo định dạng và điều kiện ECS | Lift-and-shift, OS nội bộ đặc thù | Driver/boot mode, cloud-init, license, network và khả năng khởi động |
| Image build pipeline | Dùng **Image Builder**, **OOS** hoặc Packer với bước cấu hình có phiên bản | Golden image lặp lại, audit và phát hành tự động | Pipeline và quyền build phải được kiểm soát như chuỗi cung ứng phần mềm |

Khi tạo image trực tiếp từ ECS, Alibaba Cloud tạo snapshot cho system disk và các cloud disk liên quan. Có thể **dừng instance trước khi tạo** để tăng độ nhất quán dữ liệu; nếu không thể dừng, phải thiết kế phương án quiesce/backup và hiểu giới hạn. Không khởi động/dừng/khởi động lại máy nguồn trong lúc đang tạo image vì có thể khiến tác vụ thất bại. Một số loại instance dùng local SSD/local disk có hạn chế và không hỗ trợ các thao tác image/snapshot này.

**Không lấy một máy Production đang chứa dữ liệu khách hàng làm golden image để chia sẻ**. Nên tạo một máy build riêng từ public image, chỉ cài phần mềm và cấu hình không chứa dữ liệu nghiệp vụ; dữ liệu động lấy từ dịch vụ khác khi máy khởi động theo quyền RAM Role phù hợp.

### 5.2. Image “bất biến” và vai trò của user data

Trong mô hình **immutable infrastructure**, mỗi phiên bản image là một artifact đầu vào có thể truy vết. Khi cập nhật Java runtime hoặc gói bảo mật, pipeline tạo image mới, kiểm thử rồi thay các ECS qua rolling/blue-green deployment thay vì sửa tay từng máy.

Những thông tin thay đổi theo môi trường nên giữ ngoài image:

- Endpoint RDS/OSS, URL API và tên môi trường Dev/Prod.
- Thông tin đăng nhập và secret; lấy qua KMS/secret manager/cơ chế được phép khi runtime khởi tạo.
- VPC, vSwitch, IP, hostname và DNS record.
- RAM Role, Security Group và quyền truy cập liên dịch vụ.
- Biến cấu hình riêng theo Region/AZ hoặc account.

Với hệ thống cần khởi động nhanh, có thể đưa runtime và package ổn định vào image; phần cấu hình cuối cùng đặt qua **cloud-init/user data**, quản lý cấu hình hoặc cơ chế triển khai ứng dụng. Không bao giờ coi một image chứa sẵn AccessKey là cách tối ưu startup.

## 6. Quy trình tạo golden image an toàn

### Bước 1: Định nghĩa cấu hình chuẩn

Lập bảng đặc tả image, tối thiểu gồm:

| Thuộc tính | Ví dụ minh họa | Tiêu chí kiểm chứng |
| --- | --- | --- |
| Tên phiên bản | `orders-java-base-2026.11.29-r1` | Có thể truy ngược build và commit cấu hình |
| OS | Alibaba Cloud Linux bản còn hỗ trợ | Kernel và package nằm trong vòng đời hỗ trợ |
| Kiến trúc CPU | x86_64 (nếu dùng instance x86) | Khớp instance family triển khai |
| Runtime | JDK phiên bản được doanh nghiệp phê duyệt | `java -version` và smoke test thành công |
| Agent | CloudMonitor/agent log theo chính sách tổ chức | Gửi log/metric ở máy ECS mới |
| Hardening | SSH, audit, service, firewall host | Tuân thủ baseline OS |
| Bảo mật | Không có khóa/credential được lưu cố định | Scan và kiểm tra filesystem |
| Chủ sở hữu | Platform team | Có người quản lý vòng đời và sự cố |
| Lifecycle | Build, test, approve, publish, deprecate | Có policy và lịch rà soát |

Trước khi tạo image, chọn Region và instance type kiểm thử. Đảm bảo build host dùng image OS hợp lệ, đủ dung lượng system disk, có quyền truy cập package repository và không chứa dữ liệu thật.

### Bước 2: Dựng ECS build tạm thời

Tạo ECS từ public image đã pin, trong VPC lab, Security Group hạn chế và dùng RAM Role có phạm vi tối thiểu. Cấu hình môi trường theo IaC/automation, ví dụ cập nhật OS, cài runtime, đồng bộ agent và áp dụng hardening.

Không mở SSH/RDP ra `0.0.0.0/0` chỉ để tiện build. Có thể dùng Workbench, Bastionhost hoặc phương thức vận hành được phép. Ghi lại thay đổi package và bản vá; hạn chế thao tác thủ công vì khó tái tạo.

### Bước 3: Kiểm tra phần mềm và loại bỏ dữ liệu riêng của máy

Trước khi chụp image, kiểm tra và loại bỏ theo quy trình được phê duyệt:

- AccessKey, password, private key, token, certificate private key không dành để phân phối.
- SSH `authorized_keys` không cần thiết, password mặc định, lịch sử shell và file tạm.
- Các file chứa secret như `.env`, deployment credentials, kubeconfig hoặc cấu hình cloud CLI.
- Machine identity không được nhân bản như hostname tĩnh, machine-id, DHCP leases, định danh monitoring hoặc host keys khi quy trình generalization yêu cầu.
- Dữ liệu khách hàng, file upload, log có PII, dump database, secret ở data disk.
- Cấu hình mạng cố định làm máy mới không tự lấy IP/VPC thông qua cloud-init/dịch vụ cloud.

Không xóa máy móc mọi file hệ thống bằng một script chung: một số file được cloud-init hoặc OS sử dụng trong boot, và thao tác sai có thể khiến image không khởi động. Hãy dùng quy trình generalize/sysprep tương ứng với Linux/Windows và thử nghiệm với máy mới trước khi phát hành.

Một số lệnh **chỉ để kiểm tra** trước khi chụp Linux image:

```bash
# Chạy trên build ECS theo quyền phù hợp.
cat /etc/os-release
uname -r
systemctl is-enabled cloud-init-local.service
find /home /root -name '*.pem' -o -name '*.key'
df -h
```

Lệnh tìm kiếm chỉ hỗ trợ rà soát và có thể yêu cầu quyền; nó không chứng minh toàn bộ hệ thống đã sạch secret. Cần kết hợp scanning, review build scripts và kiểm tra các đường dẫn do ứng dụng sử dụng. Với Windows, dùng quy trình **Sysprep** theo hướng dẫn ECS/Windows trước khi chụp để loại bỏ thông tin định danh máy khi phù hợp.

### Bước 4: Tạo và kiểm tra custom image

Từ ECS Console, chọn Region và instance build, gọi thao tác **Create Custom Image**, đặt tên/version và bật **Check After Creation** khi hỗ trợ. Chờ image có trạng thái **Available** rồi xem kết quả kiểm tra. Hoặc dùng API `CreateImage` với `InstanceId` hay nguồn snapshot phù hợp.

**Ví dụ mô hình quy trình (pseudo workflow, không phải YAML gọi API hợp lệ):**

```yaml
pipeline: build-golden-image
steps:
  - create_ephemeral_ecs_from_pinned_public_image
  - install_approved_os_updates_and_runtime
  - apply_hardening_and_agents
  - run_unit_smoke_and_security_checks
  - remove_credentials_and_machine_specific_state
  - stop_or_quiesce_source_for_consistency
  - create_custom_image
  - wait_until_image_available
  - launch_fresh_ecs_and_validate
  - publish_approved_image_id
  - remove_temporary_build_resources
```

Trình tự cần điều chỉnh cho công cụ OOS/Image Builder/Packer và OS thực tế. Chỉ đánh dấu image “approved” khi đã tạo một ECS mới, xác minh boot, network, package, agent và quyền truy cập; việc `CreateImage` trả thành công chưa đủ để kết luận ứng dụng chạy được.

### Bước 5: Phát hành và kiểm thử triển khai

Lưu `ImageId`, Region, OS version, build revision, checksum/manifest của artifact được tạo (nếu quy trình có), kết quả scan, chủ sở hữu và danh sách tài khoản được phép sử dụng. Kiểm thử tạo ECS mới trong VPC thử nghiệm, gắn RAM Role khác với build host và kiểm tra:

1. Máy boot thành công với đúng kernel/boot mode và driver.
2. Nhận IP/VPC/vSwitch, hostname, DNS và time synchronization đúng theo lần triển khai mới.
3. Có thể đăng nhập bằng **credential mới được cấp lúc tạo**, không dùng lại khóa của máy nguồn.
4. JDK/runtime/agent hoạt động; logs/metrics được gửi đúng account và môi trường.
5. Không có secret hoặc dữ liệu khách hàng từ build host.
6. App truy cập RDS/OSS chỉ khi role và network policy cho phép; tác vụ vượt quyền bị từ chối.
7. Đạt chỉ tiêu boot time và smoke test đã quy định, có biên bản đạt/trượt.

## 7. Shared image: chia sẻ image giữa các tài khoản

### 7.1. Khi nào cần?

Giả sử công ty tách tài khoản `Platform`, `Dev` và `Production`. Platform team tạo và kiểm duyệt golden image rồi chia sẻ cho tài khoản ứng dụng. Dev và Production dùng một OS/software baseline đã thống nhất nhưng có VPC, Security Group, RAM Role và dữ liệu riêng.

```text
Alibaba Cloud Account: platform-images
  |
  +-- Custom image: orders-base-v3 (Region R)
       |
       +-- Share -> Account: orders-dev (Region R)
       |              |
       |              +-- ECS Dev từ Shared Image
       |
       +-- Share -> Account: orders-prod (Region R)
                      |
                      +-- ECS Prod từ Shared Image
```

Việc chia sẻ chỉ cấp **quyền sử dụng image theo cơ chế ECS**, không cấp quyền truy cập các ECS đang chạy, tài khoản, secret hoặc VPC của bên chủ. Bên nhận tự chọn instance type, disk, RAM Role, vSwitch, Security Group và trả các khoản phí thuộc tài khoản của mình.

### 7.2. Hai cách chia sẻ phổ biến

Theo tài liệu ECS hiện hành, chủ sở hữu có thể:

1. **Chia sẻ cho account ID cụ thể:** thích hợp khi số ít tài khoản nhận đã xác định. Chủ image dùng thao tác chia sẻ trong tab **Custom Images** hoặc API `ModifyImageSharePermission`.
2. **Chia sẻ qua tổ chức Resource Directory/Resource Sharing:** thích hợp doanh nghiệp nhiều tài khoản hoặc nhóm Folder. Cần đủ điều kiện và quyền Resource Directory/Resource Sharing; chính sách chia sẻ cập nhật khi membership thay đổi theo tính năng hỗ trợ.

Không kết hợp trùng lặp cách chia sẻ theo account và theo tổ chức cho cùng một đối tượng khi tài liệu cảnh báo có thể gây không nhất quán quyền. Quản lý danh sách đối tượng nhận, ai phê duyệt, mục đích sử dụng và thời hạn chia sẻ.

### 7.3. Những giới hạn thường gây hiểu nhầm

| Tình huống | Quy tắc nên nhớ |
| --- | --- |
| Chủ sở hữu ở Region A, người nhận ở Region B | Image không được chia sẻ trực tiếp xuyên Region; cần **copy** custom image đến Region đích rồi chia sẻ cho account đích |
| Hai tài khoản cùng Region | Chủ có thể chia sẻ custom image theo quyền và quota hiện hành |
| Bên nhận muốn sửa, xóa hoặc cập nhật nội dung shared image gốc | Không có quyền đối với image gốc; cần copy thành **custom image của mình** để quản lý độc lập |
| Bên nhận muốn chia sẻ tiếp shared image | Không thể trực tiếp **re-share** shared image. Cần copy thành custom image do mình sở hữu rồi áp dụng quy trình chia sẻ được phép |
| Shared image có mã hóa | Có thêm điều kiện KMS/CMK, role chia sẻ, quyền key và danh sách Region được hỗ trợ; phải đối chiếu quy định chính thức |
| Custom image từ Marketplace hoặc OS có license | Có thể chịu hạn chế chia sẻ theo nguồn image/Alibaba Cloud site, đồng thời phát sinh phí license khi tạo ECS |
| Chủ xóa image hoặc ngừng chia sẻ | Có thể ảnh hưởng khả năng tái tạo/khởi tạo lại system disk từ image; cần kế hoạch phụ thuộc và copy phù hợp |

**Lưu ý về encrypted shared images:** các yêu cầu có thể thay đổi theo thời điểm. Tài liệu ECS mô tả việc dùng customer-managed key (CMK), quyền KMS và role chuyên dụng như `AliyunECSShareEncryptImageDefaultRole`; cần kiểm tra Region và điều kiện hỗ trợ mới nhất trước khi triển khai. Không nên giả định mọi encrypted image đều chia sẻ được như bản không mã hóa.

### 7.4. Đánh giá độ tin cậy của image nhận được

Alibaba Cloud không bảo đảm tính toàn vẹn hoặc bảo mật của shared image từ tài khoản khác. Bên nhận phải xác minh:

- **Account owner:** ID tài khoản cấp image có thuộc tổ chức/đối tác được phê duyệt hay không?
- **Nguồn build:** image xuất phát từ public image nào, pipeline nào, đã kiểm thử và scan ở đâu?
- **Nội dung:** không có secret, password mặc định, SSH keys, agent lạ, user không cần thiết hoặc phần mềm rủi ro.
- **Vòng đời:** ai vá OS, khi nào phiên bản mới được chia sẻ, khi nào phiên bản cũ được thu hồi?
- **Quyền phụ thuộc:** image mã hóa sử dụng CMK nào, KMS grants còn hiệu lực bao lâu?
- **Phương án tự chủ:** có cần copy thành custom image của bên nhận để phục vụ DR/rollback và tránh phụ thuộc người chia sẻ không?

Với Production, nên yêu cầu bằng chứng provenance/kiểm thử từ Platform team và thử lại trên ECS tạm trong tài khoản nhận. Image được chia sẻ từ một account nội bộ vẫn có thể chứa secret đã quên hoặc phần mềm chưa vá.

## 8. Cross-Region: sao chép khác với chia sẻ

**Share** giải quyết quyền giữa **các tài khoản** trong cùng Region. **Copy** giải quyết việc có image phù hợp ở **Region khác** hoặc thay đổi trạng thái mã hóa theo khả năng ECS. Hai thao tác có mục đích khác nhau.

```text
Account Platform / Region A
  Custom Image orders-v3
        |
        | CopyImage (cross-region)
        v
Account Platform / Region B
  Custom Image orders-v3-copy
        |
        | Share
        v
Account Production / Region B
  Shared Image -> Tạo ECS mới
```

Các điểm cần kiểm tra:

- Image copy ở Region đích có **Image ID riêng**; IaC phải tham chiếu đúng Image ID cho từng Region.
- Đợi trạng thái `Available` trước khi tạo ECS mới; việc copy có thể mất thời gian tùy image size và trạng thái.
- Tài khoản nhận chỉ có shared image tại Region gốc có thể **copy shared image thành custom image cùng Region**, rồi mới copy custom image đó sang Region đích nếu quy trình và quyền cho phép.
- Copy custom image có thể dùng để mã hóa lại hoặc thay đổi CMK theo chức năng hỗ trợ. Không suy ra copy sẽ giải mã image đã mã hóa thành bản không mã hóa.
- Với mô hình DR đa Region, ngoài image còn phải chuẩn bị VPC, subnet, data replication, secret, load balancer và DNS; copy image không tự đảm bảo RPO/RTO.

### 8.1. Ví dụ bảng phát hành đa Region

| Môi trường | Region | Account | Image type tại đích | Quản trị phiên bản |
| --- | --- | --- | --- | --- |
| Golden image build | Region A | Platform | Custom | `orders-base-v3`, Image ID gốc |
| ECS Dev | Region A | Dev | Shared | Dùng Image ID nhận từ Platform |
| ECS Production | Region A | Prod | Shared hoặc bản custom đã copy | Pin version đã kiểm thử |
| ECS dự phòng | Region B | Prod | Shared copy tại Region B hoặc custom do Prod sở hữu | ID riêng của Region B; kiểm tra boot/driver |

Không hardcode một Image ID vào template triển khai cho mọi Region. Dùng bảng ánh xạ có version và cơ chế kiểm thử tương ứng.

## 9. Tương thích image với ECS instance và hệ điều hành

Ngay cả image đã `Available` vẫn có thể không phù hợp instance type cụ thể:

| Khía cạnh | Vấn đề thường gặp | Cách xác minh |
| --- | --- | --- |
| CPU architecture | Image x86_64 nhưng instance ARM/Yitian hoặc ngược lại | So khớp kiến trúc OS/instance family |
| Boot mode | Instance UEFI-only nhưng image chỉ hỗ trợ BIOS | Kiểm tra thuộc tính boot mode của image |
| Storage interface | Instance yêu cầu NVMe nhưng image không có driver hoặc thuộc tính NVMe phù hợp | Kiểm tra driver/thuộc tính và instance support |
| OS version/EOL | Kernel cũ không nhận bản vá hoặc không hỗ trợ instance generation mới | Tra OS lifecycle/compatibility và chạy boot test |
| Windows | Yêu cầu phiên bản, license, CPU/RAM và quy tắc kích hoạt | Kiểm tra hướng dẫn Windows image và instance specification |
| System disk | Image yêu cầu dung lượng system disk lớn hơn cấu hình tạo ECS | Chọn disk đủ dung lượng theo image |
| Data disk | Image kèm data disk hoặc `fstab` trỏ sai UUID | Kiểm tra mount/fstab và dữ liệu được tạo |
| Region | Image không hiển thị ở Region triển khai | Copy custom image hoặc chọn public image đúng Region |
| Encryption | Bên nhận thiếu quyền CMK/KMS hoặc cấu hình disk encryption sai | Xác minh policy và key availability |
| Software license | OS/Marketplace license không phù hợp hoặc chưa được cấp quyền | Rà soát điều khoản và phí image |

**Triệu chứng không thấy image trong console** thường liên quan Region, loại instance, kiến trúc, boot mode, driver, trạng thái image hoặc quyền chia sẻ. Không xử lý bằng cách chọn đại image gần giống để “thử” trong Production.

## 10. Image family và chính sách phiên bản

Một Golden Image cần chiến lược versioning rõ:

- Image name có version và ngày build, ví dụ `orders-base-2026.11.29-r1`.
- Tag có `Owner`, `Purpose`, `OSVersion`, `BuildCommit`, `SecurityBaseline`, `Approved`.
- Lưu Image ID của mỗi Region/account, kết quả boot test, scan report và ngày EOL dự kiến.
- Chỉ phát hành sau phê duyệt; không sửa “ngầm” phiên bản đã dùng cho Production.
- Có ít nhất một phiên bản trước đã kiểm thử để rollback khi bản mới lỗi.

### 10.1. Image family hoạt động thế nào?

Alibaba Cloud ECS có **Image Family** để nhóm nhiều custom images liên quan. Với API tạo ECS hỗ trợ `ImageFamily`, ECS có thể chọn image **Available mới nhất trong family ở Region đích**. Việc deprecate phiên bản mới có thể khiến hệ thống chọn phiên bản cũ hơn cho lần tạo ECS tiếp theo theo quy tắc family.

Lợi ích: giúp pipeline mở rộng dùng bản image chuẩn mới mà không phải cập nhật Image ID theo cách thủ công trong mọi chỗ.

Rủi ro: nếu pipeline tự tạo ECS Production bằng “latest in family”, việc phát hành image mới có thể đổi đầu vào của **những instance tạo sau đó** trong khi các ECS cũ vẫn chạy image trước. Vì thế phải có bước approve/rollout rõ ràng, hoặc pin `ImageId` cho mỗi bản phát hành Production; kiểm thử cả hành vi Auto Scaling tạo instance mới.

**Deprecate image không tự cập nhật hoặc rollback các ECS đang chạy.** Muốn thay đổi máy đang phục vụ cần quy trình rollout/tạo máy mới riêng.

### 10.2. Cập nhật image đúng vòng đời

```text
Public/base image mới
        |
Build image version N+1
        |
Security / configuration checks
        |
Fresh ECS boot + application smoke tests
        |
Dev -> Staging -> Production canary
        |
Approve + publish / pin Image ID
        |
Keep N for rollback, deprecate theo chính sách
```

Có thể tự động hóa bằng Image Builder, OOS hoặc Packer. Việc image tự cập nhật package không có nghĩa tất cả ECS cũ đã nhận bản vá: cần patch tại chỗ nếu chính sách cho phép hoặc thực hiện rolling replacement bằng image mới.

## 11. Chi phí image, snapshot và bản quyền

Tổng chi phí khi dùng image không chỉ là tiền thuê ECS.

| Khoản phí | Khi phát sinh | Điều cần đo |
| --- | --- | --- |
| ECS compute | Khi chạy hoặc sử dụng ECS theo hình thức tính phí | Instance type, số lượng, thời gian |
| Cloud disk | System/data disk được tạo từ image | Loại disk, dung lượng và hiệu năng |
| Snapshot storage | Custom image chứa snapshot các cloud disk, kể cả sau khi build host bị xóa | Dung lượng snapshot được tính phí, số phiên bản và retention |
| OS/software license | Public/custom/shared image có nguồn từ OS thương mại hoặc image trả phí | License theo image/Region/instance; không mặc định miễn phí |
| Cross-region copy | Hoạt động copy/transfer và snapshot lưu trữ ở Region đích theo bảng giá | Số image, dung lượng dữ liệu và vùng |
| Image build pipeline | ECS tạm, network, OSS/log và công cụ scan | Tần suất build và thời gian tài nguyên tạm tồn tại |
| Running services | Public EIP, RAM/KMS, CloudMonitor/SLS và dịch vụ liên quan theo cấu hình | Chi phí vận hành tổng thể |

Việc **share image** tự nó thông thường miễn phí; bên nhận vẫn trả chi phí ECS và license khi tạo instance từ shared image có nguồn là image trả phí. Image custom có snapshot liên quan có thể tiếp tục phát sinh phí lưu trữ **sau khi ECS nguồn được release**. Không xóa snapshot được image tham chiếu một cách tùy tiện; phải quản lý vòng đời image và snapshot theo cơ chế ECS.

Một chính sách FinOps tốt cần quota image, retention version, chủ sở hữu từng image, báo cáo image không dùng và phê duyệt xóa. Trước khi xóa image, kiểm tra tài khoản nhận đang phụ thuộc, Auto Scaling launch configuration, IaC, DR và khả năng reinitialize system disk.

## 12. Chọn loại image theo kịch bản

| Tình huống | Đề xuất ban đầu | Lý do |
| --- | --- | --- |
| Tạo một ECS Linux để học dịch vụ | Public image còn hỗ trợ | Đơn giản, nguồn chính thức, dễ cấu hình |
| Triển khai hàng chục ECS cùng JDK/agent/security baseline | Custom image từ pipeline golden image | Đồng nhất, dễ kiểm thử và rút ngắn bootstrap |
| Platform team cung cấp baseline OS cho nhiều tài khoản | Shared image từ custom image đã được phê duyệt | Phân phối xuyên account, tách quyền vận hành |
| Nhiều tài khoản thuộc một Resource Directory | Chia sẻ custom image qua Resource Sharing hoặc account cụ thể | Quản trị danh sách được cấp quyền theo tổ chức |
| DR ở Region khác | Copy custom image sang Region đích, sau đó share nếu cần | Image có phạm vi Region |
| Đối tác gửi image không rõ nguồn | Chưa triển khai Production; yêu cầu provenance và kiểm thử | Shared image có thể chứa credential/malware |
| Ứng dụng dùng Windows Server bản quyền thương mại | Public/custom/shared phù hợp license | Bản quyền và support ảnh hưởng chi phí |
| Workload cần boot UEFI/NVMe/ARM | Chọn image đã xác nhận tương thích instance | Tránh lỗi boot hoặc image không xuất hiện |
| OS/app thay đổi hàng tuần | Pipeline build và phát hành image phiên bản hóa | Rà soát và rollback có chứng cứ |

**Cây quyết định:**

```mermaid
flowchart TD
    A["Cần tạo ECS"] --> B{"Có baseline OS/phần mềm riêng phải tái sử dụng?"}
    B -->|Không| P["Chọn public image còn hỗ trợ"]
    B -->|Có| C{"Baseline thuộc tài khoản tạo ECS?"}
    C -->|Có| U["Chọn custom image đã kiểm duyệt"]
    C -->|Không| S["Chọn shared image từ owner tin cậy"]
    P --> V["Kiểm tra Region, CPU, boot mode, disk và license"]
    U --> V
    S --> V
    V --> R{"Image có sẵn ở Region đích?"}
    R -->|Không| X["Copy custom image sang Region / share đúng account"]
    R -->|Có| T["Tạo ECS lab, boot test, security scan, smoke test"]
    X --> T
    T --> D{"Kiểm thử đạt?"}
    D -->|Có| E["Phê duyệt version và triển khai theo quy trình"]
    D -->|Không| F["Sửa nguồn image, build lại và thử lại"]
```

Cây này là hướng dẫn chọn nguồn image, chưa thay thế các điều kiện kiểm toán và giấy phép cụ thể.

## 13. Quy trình tạo ECS từ image trong một môi trường thật

### Bước 1: Chốt yêu cầu

Ghi môi trường Dev/Production, account, Region, AZ, VPC, vSwitch, ECS instance family, CPU architecture, OS và license, dung lượng disk, HA và khả năng tái tạo. Nếu chạy ứng dụng nghiệp vụ, xác định RDS/OSS endpoint, IAM và cơ chế truy xuất secret độc lập image.

### Bước 2: Chọn đúng tab image

Trong ECS Console khi tạo instance, chọn nhóm **Public Images**, **Custom Images** hoặc **Shared Images**. Với custom/shared, kiểm tra image ID, owner, Region, trạng thái `Available`, nguồn gốc và phiên bản; với public, chọn OS còn hỗ trợ và khớp nhu cầu.

### Bước 3: Kiểm tra khả năng tương thích

Đối chiếu instance type, processor, boot mode, NVMe driver, system disk, data disk và hóa đơn license. Nếu image không xuất hiện, kiểm tra điều kiện này và quyền được chia sẻ trước khi sửa các tài nguyên khác.

### Bước 4: Cấp quyền và tạo máy

Chọn vSwitch và Security Group thích hợp, RAM Role cho ứng dụng, SSH key pair/mật khẩu mới và các disk cần thiết; cấu hình user data nếu phải lấy thông số môi trường. Tránh để secret và public endpoint không cần thiết trong image hoặc tham số boot.

### Bước 5: Xác minh và đưa vào pool

Kiểm tra OS, cloud-init/agent, service, logging, RAM Role, khả năng kết nối đúng tới RDS/OSS, health check, dữ liệu thử nghiệm và quyền bị từ chối. Chỉ thêm máy vào ALB/Auto Scaling khi smoke test hoàn tất. Ghi image ID vào inventory của pool.

### Bước 6: Theo dõi vòng đời

Giám sát bản vá CVE, OS EOL, image version sử dụng trên ECS mới/cũ, dung lượng snapshot, license và chủ sở hữu. Khi phát hành image N+1, chuẩn bị rollout/rollback thay vì hy vọng ECS đang chạy tự thay đổi theo image mới.

## 14. Xử lý sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách xác minh/xử lý |
| --- | --- | --- |
| Không thấy custom image khi tạo ECS | Chọn sai Region, image chưa `Available`, sai instance type/architecture, RAM không đủ quyền | Kiểm tra Region, image status, UEFI/NVMe/CPU và policy |
| Không thấy shared image | Chưa share đúng account, sai Region, quyền nhận đã bị thu hồi | Kiểm tra owner/recipient, share status và Region |
| ECS từ custom image không boot | Driver/boot mode sai, cloud-init hoặc cấu hình đĩa/fstab lỗi | Boot test trên instance type phù hợp, xem serial console/log |
| ECS mới dùng hostname/IP hoặc SSH key của máy gốc | Image chứa machine-specific config/credentials | Generalize, xóa key/secret theo quy trình và build lại |
| Shared image không dùng được sau khi trước đó vẫn chạy | Chủ sở hữu xóa/thu hồi image, key mã hóa không hợp lệ hoặc nguồn không còn | Kiểm tra share status/KMS và kế hoạch copy image độc lập |
| Không thể re-share shared image | Không phải custom image do tài khoản mình sở hữu | Copy thành custom image rồi đánh giá quyền chia sẻ |
| Copy image sang Region khác thất bại | Image chưa Available, hạn chế Marketplace/CMK/Region/quota | Xem trạng thái, quyền KMS và ràng buộc nguồn image |
| ECS tạo được nhưng app không kết nối RDS/OSS | Image không mang theo VPC, role, security policy hay endpoint cũ không phù hợp | Cấu hình network/IAM/runtime riêng cho môi trường |
| Phí image còn sau khi xóa ECS build | Snapshot của custom image và license chưa được giải phóng | Kiểm tra image/snapshot còn dùng và phí theo billing |
| Tạo ECS mới từ Image Family nhưng khác bản trước | Family tự chọn image `Available` mới nhất trong Region | Pin Image ID hoặc quản lý promote/deprecate có phê duyệt |
| Image dùng được nhưng OS đã EOL | Chính sách chọn image bỏ qua lifecycle hoặc pipeline không cập nhật | Chọn OS có hỗ trợ, kế hoạch migration và patch |

Khi xử lý lỗi, ghi rõ **Account ID, Region, Image ID, image type, instance type, OS/arch, thao tác API, request ID và trạng thái key mã hóa**. Không giải quyết bằng cách cấp `AdministratorAccess` rộng cho pipeline mà chưa xác định quyền thực sự thiếu.

## 15. Bài thực hành: phân phối golden image cho Dev và Production

### 15.1. Bối cảnh

Doanh nghiệp có hai tài khoản `platform-build` và `orders-dev`, cùng triển khai ECS tại một Region. Platform team muốn tạo baseline Linux có JDK và monitoring agent, sau đó share cho Dev để tạo máy kiểm thử. Ở giai đoạn mở rộng, doanh nghiệp cần đưa image sang Region thứ hai và account Production.

Nếu không có quyền tạo nhiều account hoặc nguồn chi phí, người học có thể làm bản thiết kế/quy trình giả lập; không cần chia sẻ dữ liệu thật.

### 15.2. Yêu cầu thực hành

1. **Chọn image gốc:** ghi OS/phiên bản hỗ trợ, Region, architecture, boot mode, license và lý do chọn public image.
2. **Thiết kế build:** mô tả ECS build tạm, package và hardening, danh sách secret phải loại bỏ, kiểm tra machine identity, phiên bản JDK và agent.
3. **Tạo custom image:** trong lab hoặc theo quy trình, tạo image từ instance/snapshot, chờ `Available`, chạy **Image Check** nếu được hỗ trợ.
4. **Thử image:** tạo ECS mới từ custom image trong VPC lab, kiểm tra boot, SSH key mới, network, agent, runtime và không có secret từ nguồn.
5. **Chia sẻ sang Dev:** dùng account ID hoặc Resource Sharing nếu lab cho phép; kiểm tra shared image hiển thị đúng Region/tài khoản và có thể tạo ECS.
6. **Cross-Region:** mô tả thứ tự `copy custom image → share tới account Region đích`, ghi Image ID khác nhau giữa các Region.
7. **Kiểm soát chi phí:** lập bảng ECS build, system/data disk, snapshot, license, copy và thời gian retention; mô tả cách ngừng phát sinh phí sau lab.
8. **Phiên bản và rollback:** giả sử baseline N+1 làm JDK lỗi; đề xuất cách quay lại image N cho các ECS tạo mới và cách thay máy đang chạy.
9. **Bảo mật:** chứng minh image được chia sẻ chỉ chứa cấu hình chung; thông số riêng môi trường/secret được cấp khi ECS khởi động theo role hợp lệ.

### 15.3. Ma trận kiểm thử

| Test | Hành động | Kỳ vọng và bằng chứng |
| --- | --- | --- |
| T01 | Xem thông tin custom image | Đúng owner/Region, `Available`, OS/arch/version đã đăng ký |
| T02 | Tạo ECS từ image trong Region nguồn | Boot thành công, phần mềm và agent đúng version |
| T03 | Đăng nhập ECS mới bằng key pair mới | Thành công, không có preset credential của build host |
| T04 | Thử tìm secret/SSH key cũ trong ECS mới | Không phát hiện dữ liệu nhạy cảm không được phép |
| T05 | Chia sẻ sang `orders-dev` | Image xuất hiện trên tab Shared Images và tạo ECS được |
| T06 | Thử chạy image tại Region khác mà chưa copy | Không có image khả dụng hoặc bị từ chối theo phạm vi Region |
| T07 | Copy image rồi triển khai ở Region B | Image ID mới, tạo ECS và smoke test đạt |
| T08 | Thu hồi quyền chia sẻ trong lab | Không thể tạo ECS mới từ quyền bị thu hồi; đánh giá ảnh hưởng với máy đã tạo |
| T09 | Đổi sang image version N+1 có lỗi trong lab | Có thể chọn lại N để tạo máy mới và rollout/rollback an toàn |
| T10 | Kiểm tra chi phí sau release build ECS | Xác nhận snapshot/image còn hay đã xóa theo retention và billing |

**Đầu ra yêu cầu:** bảng quyết định public/custom/shared, sơ đồ luồng tạo–copy–share, checklist làm sạch image, Image ID/Region/account mapping, biên bản test, báo cáo chi phí và runbook rollback. Để nghiệm thu triển khai thật, cần chứng minh test T03/T04 đạt trước khi mở rộng chia sẻ.

## 16. Checklist trước khi đưa image vào Production

- [ ] Đã xác định image type và chủ sở hữu; shared image có nguồn được phê duyệt.
- [ ] Region, CPU architecture, boot mode, NVMe driver, disk và license phù hợp instance family.
- [ ] OS còn trong vòng đời hỗ trợ; các bản vá bảo mật và version runtime được ghi nhận.
- [ ] Không còn AccessKey, password mặc định, SSH private key, token, secret, dữ liệu khách hàng hoặc định danh máy không nên nhân bản.
- [ ] Golden image có build log, scan report, Image ID và nhãn version được phê duyệt.
- [ ] Đã tạo ít nhất một ECS mới để kiểm chứng boot, network, RAM Role, monitoring, service và quyền truy cập.
- [ ] Shared image chỉ cấp cho account/organization được phê duyệt; biết phạm vi Region và giới hạn mã hóa KMS.
- [ ] Cross-Region copy có Image ID đúng, quyền key, kết quả smoke test và tài liệu ánh xạ.
- [ ] Chính sách Image Family/latest so với pin version được xác định cho Auto Scaling/Production.
- [ ] Có image N dự phòng, runbook rollout/rollback và quyền kiểm soát thay đổi.
- [ ] Có owner, lịch vá OS, ngày EOL dự kiến và retention image/snapshot phù hợp.
- [ ] Đã dự toán ECS, snapshot, license OS và chi phí phát hành đa Region.

## 17. Nguồn tài liệu Alibaba Cloud để triển khai thực tế

Các hướng dẫn chính thức sau hữu ích khi kiểm tra điều kiện cụ thể của Region, instance type và tài khoản:

- [ECS Image overview](https://www.alibabacloud.com/help/en/ecs/user-guide/image-overview) — các loại image, nguồn gốc, yêu cầu chọn và hỗ trợ.
- [Public images](https://www.alibabacloud.com/help/en/ecs/user-guide/public-mirroring-overview) — OS công khai, vòng đời và bản quyền.
- [Custom images overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-36) — nguồn tạo, image automation, giới hạn và thao tác quản trị.
- [Create a custom image from an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-custom-image-from-an-instance) — snapshot, image check và lưu ý data consistency.
- [Create a custom image from a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-custom-image-from-a-snapshot) — điều kiện system disk snapshot.
- [Share a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/share-a-custom-image/) — cùng Region, account share và Resource Directory.
- [Use shared images](https://www.alibabacloud.com/help/en/ecs/user-guide/use-shared-images) — sử dụng/copy shared image và giới hạn.
- [Copy a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-an-image) — triển khai đa Region, copy/encrypt.
- [Create ECS from custom or shared image](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-ecs-instance-by-using-a-custom-image) — điều kiện Image ID/Region và lưu ý instance type.
- [Avoid preset credentials in custom images](https://www.alibabacloud.com/help/en/ecs/user-guide/avoid-using-default-login-credentials-in-images) — bảo vệ khóa đăng nhập.
- [Image family overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-37) — phiên bản mới nhất và rollback.
- [Image billing](https://www.alibabacloud.com/help/en/ecs/images) — license OS và snapshot.

**Ghi chú triển khai:** Các tên tài khoản, Image ID, thời điểm build, hệ điều hành, sơ đồ và số liệu trong bài chỉ là ví dụ. Khả năng chia sẻ image được mã hóa, quota, license, trạng thái hỗ trợ OS và danh mục image có thể thay đổi theo Region/edition/thời điểm. Trước khi phát hành Production, luôn đối chiếu tài liệu ECS của môi trường đang dùng và kiểm thử bằng ECS mới với quyền, mạng và dữ liệu mô phỏng phù hợp.
