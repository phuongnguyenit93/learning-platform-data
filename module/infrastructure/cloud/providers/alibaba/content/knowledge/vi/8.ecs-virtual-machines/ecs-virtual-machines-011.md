# Tạo image chuẩn và triển khai lại máy chủ ECS trên Alibaba Cloud

## 1. Vấn đề: làm sao tái tạo máy chủ mà không phụ thuộc thao tác thủ công?

Doanh nghiệp vận hành ứng dụng đặt hàng Orders trên nhiều ECS trong Alibaba Cloud. Các máy ban đầu được cài JDK, agent giám sát và cấu hình bảo mật bằng tay. Sau một thời gian, từng máy chạy package khác nhau; đội vận hành không biết chắc máy nào đã vá lỗi bảo mật. Khi một ECS hỏng hoặc cần triển khai phiên bản runtime mới, việc cài lại từ đầu tốn công, dễ sai và kéo dài thời gian khôi phục.

Giải pháp là tạo **image chuẩn (golden image)** có phiên bản, kiểm thử và phát hành có kiểm soát. Từ image đó, hệ thống có thể **tạo những ECS mới** rồi chuyển lưu lượng từ máy cũ sang máy mới. Đây là mô hình *immutable infrastructure*: thay thế instance theo phiên bản thay vì dựa vào việc sửa tay trên máy đang phục vụ.

Trong chương **Máy chủ ảo ECS** thuộc module **CLOUD_PROVIDERS_ALIBABA**, bài học tập trung vào quy trình thực hành:

1. Chuẩn hóa cấu hình nguồn và cách build image.
2. Tạo custom image từ ECS hoặc dùng **Image Builder / CloudOps Orchestration Service (OOS)**.
3. Làm sạch thông tin riêng của máy, xác minh boot, bảo mật và ứng dụng.
4. Phát hành image có version và dùng nó để tạo ECS mới.
5. Thay thế máy trong hệ thống đang chạy qua **ALB, Auto Scaling** hoặc triển khai blue/green.
6. Quan sát lỗi, bảo toàn dữ liệu và rollback khi không đạt tiêu chí.

Đây không chỉ là thao tác bấm **Create Custom Image**: điều quan trọng là chứng minh **một instance khác có thể phục vụ đúng nghiệp vụ từ image đã phát hành**, với mạng, quyền truy cập và dữ liệu của môi trường mới.

### 1.1. Kết quả học tập

Sau bài, người học có thể:

- Mô tả thành phần nào được lưu trong custom image và thành phần nào phải cấu hình ngoài image.
- Thiết kế build pipeline tự động, tái tạo được, không lưu AccessKey hoặc dữ liệu cá nhân trong image.
- Tạo image có trạng thái `Available`, kiểm tra bằng Image Check và thực hiện smoke test trên ECS mới.
- Triển khai lại một máy, một nhóm máy thủ công hoặc một **ECS-type Auto Scaling group** theo phương án phù hợp.
- Phân biệt **Instance Refresh** (tạo máy mới rồi thay thế dần) với **Rolling Update** (có thể cập nhật image tại chỗ và restart).
- Xác định cách giữ state/volume, health check, kết nối đang mở và tiêu chí rollback.
- Lập kế hoạch chi phí snapshot/image, năng lực dự phòng theo Availability Zone và quyền RAM tối thiểu.

## 2. Image chuẩn là gì? Phạm vi của một bản sao ECS

**Custom image** là một image ECS do tài khoản tạo từ instance, snapshot hoặc nguồn image hợp lệ. Nó chứa dữ liệu đĩa được chụp và các thuộc tính hệ điều hành liên quan, giúp khởi tạo máy mới có software baseline tương tự.

```text
Public OS Image đã chọn phiên bản
             |
             v
    ECS build tạm trong VPC lab
       + OS update / hardening
       + JDK / runtime / agent
       + cấu hình không chứa secret
             |
      Clean + Validate
             |
             v
  Custom Image "orders-base-v3"
             |
      Release / Approve
             |
       +-----+---------+
       |               |
       v               v
    ECS mới A       ECS mới B
  vSwitch AZ-A    vSwitch AZ-B
       |               |
       +-------+-------+
               |
          ALB server group
```

### 2.1. Image có thể chứa những gì?

| Thành phần | Có thể nằm trong image? | Hành động thiết kế |
| --- | --- | --- |
| Hệ điều hành, kernel, driver | Có | Pin phiên bản đã được kiểm thử |
| Package, JDK, ứng dụng, agent | Có nếu đã cài trong máy nguồn | Ghi version, checksum/build provenance |
| System disk | Có, theo snapshot liên quan | Đảm bảo khả năng boot và dung lượng disk |
| Data disk của ECS nguồn | Có thể được chụp cùng image theo cách tạo image | Tuyệt đối rà soát PII, database và file bí mật |
| Hostname, machine-id, SSH host keys, file log | Có thể được nhân bản từ nguồn | Generalize, làm sạch theo OS rồi kiểm thử boot |
| AccessKey, token, password trong file | Có thể bị sao chép ngoài ý muốn | **Không đưa vào image; rà soát trước phát hành** |
| VPC, vSwitch, private IP, public EIP | Không được nhân bản như tài nguyên mạng cloud hoàn chỉnh | Cấu hình khi tạo ECS mới |
| Security Group, RAM Role, key pair mới | Không phải quyền gắn sẵn được cấp cho máy mới qua image | Cấu hình rõ trong launch template/đợt tạo máy |
| ALB, DNS, Auto Scaling group, RDS/OSS | Không phải thành phần được tự tạo từ image | Dùng IaC và cấu hình dịch vụ riêng |

Theo tài liệu ECS, tạo custom image từ một instance sử dụng snapshot của **system disk và các cloud disk data liên quan**. Vì vậy **chụp image từ máy có dữ liệu khách hàng là rủi ro rò rỉ dữ liệu**, đặc biệt nếu image sau đó được chia sẻ giữa tài khoản. Image không thay thế quy trình backup nhất quán ở lớp database.

### 2.2. Image và cấu hình khởi tạo là hai lớp khác nhau

Để giữ image dễ tái sử dụng, phân chia:

- **Trong image:** baseline OS, binary/agent, runtime version, cấu hình bảo mật chung, dependencies ổn định.
- **Khi tạo ECS:** instance type, Region/AZ, VPC/vSwitch, Security Group, RAM Role, system/data disk, hostname/credentials mới, User Data.
- **Khi app chạy:** secret, endpoint RDS/OSS, tên môi trường, feature flag, dynamic config và dữ liệu nghiệp vụ.

Nếu đưa `orders-prod-db.internal`, AccessKey Production hoặc IP cứng của ECS nguồn vào image, bản image đó không còn phù hợp để nhân bản an toàn cho Dev, Staging và Production.

## 3. Kiến trúc ví dụ: ứng dụng Orders trên hai Availability Zone

Giả sử doanh nghiệp sử dụng:

| Thành phần | Cấu hình minh họa | Vai trò |
| --- | --- | --- |
| Region | Một Region hỗ trợ hai AZ phù hợp | Phạm vi triển khai |
| VPC | `10.42.0.0/16` | Mạng ứng dụng |
| vSwitch AZ A | `10.42.0.0/24` | ECS application ở AZ A |
| vSwitch AZ B | `10.42.1.0/24` | ECS application ở AZ B |
| ALB | Listener HTTPS `443`, server group `orders-api` | Điểm nhận traffic |
| ECS | 4 máy ban đầu (2 mỗi AZ), chạy `orders-api` | Backend stateless |
| RDS | Cấu hình HA theo sản phẩm/Region hỗ trợ | Dữ liệu giao dịch |
| OSS | Lưu file nghiệp vụ qua endpoint và RAM Role | Object storage |
| SLS/CloudMonitor | Log, metric, alert | Quan sát quá trình rollout |
| Auto Scaling | ECS-type scaling group (nếu sử dụng) | Tạo và thay ECS từ cấu hình/version |

```mermaid
flowchart TD
    C["Client"] --> D["orders.example.com / DNS"]
    D --> LB["ALB HTTPS 443"]
    subgraph VPC["VPC Orders"]
      subgraph A["AZ A"]
        A1["ECS old-A / new-A"]
      end
      subgraph B["AZ B"]
        B1["ECS old-B / new-B"]
      end
      SG["Server group + health checks"]
      LB --> SG
      SG --> A1
      SG --> B1
    end
    A1 --> DB["RDS / OSS / dịch vụ dùng chung"]
    B1 --> DB
```

Sơ đồ thể hiện **mục tiêu chuyển phiên bản có kiểm soát**. RDS và OSS có cách triển khai, endpoint và HA riêng; không giả định dữ liệu tự được sao chép vì ECS đã ở hai AZ.

**Điều kiện quan trọng:** những backend cũ và mới phải cùng xử lý đơn hàng một cách nhất quán trong thời gian song song. Nếu image mới thay đổi schema database không tương thích ngược, rollback bằng cách đưa ECS cũ trở lại có thể gây lỗi.

## 4. Xác định tiêu chuẩn golden image trước khi build

Một image tốt phải có **nguồn gốc**, **tính tái tạo**, **tiêu chí nghiệm thu** và **chủ sở hữu**.

### 4.1. Phiếu đặc tả image

| Thuộc tính | Giá trị ví dụ | Kiểm chứng |
| --- | --- | --- |
| Tên | `orders-java-base-2026.11.29-r1` | Có version, không ghi đè ngầm |
| OS | Alibaba Cloud Linux bản còn hỗ trợ | OS release/kernel/patch level |
| CPU architecture | x86_64 | Khớp ECS instance family |
| Boot mode / driver | Theo instance đích | Kiểm tra UEFI/NVMe và boot test |
| Runtime | JDK phiên bản được nhóm duyệt | `java -version` |
| Agent | Monitoring, log collection, security agent | Online/đúng account sau khi boot |
| Hardening | Baseline SSH, audit, time sync, package | Security scan và checklist |
| Application | Artifact build cụ thể (nếu bake vào image) | Git revision và smoke test |
| Dữ liệu nhạy cảm | Không có | Credential/secret scan và review |
| Image ID | Mã image `m-...` theo Region | Ghi vào release manifest |
| Owner | Platform team | Người phê duyệt và lịch bảo trì |
| TTL/version policy | Theo lịch phát hành, EOL và retention | Kế hoạch thay thế, rollback và xóa |

Không dùng nhãn `latest` như một bằng chứng phiên bản. Với Production, nên ghi một **Image ID bất biến cụ thể của Region**, baseline version và bản ghi kiểm thử cho từng đợt rollout.

### 4.2. Điều kiện tương thích

Trước khi chụp image, kiểm tra kiến trúc CPU, boot mode, OS support, cloud-init, driver và disk. Một custom image x86_64 không mặc định chạy trên ECS ARM; image cũ có thể không có NVMe driver hoặc cách boot phù hợp instance generation mới.

Với Linux, xác minh `fstab`, phân vùng và dịch vụ boot; với Windows, sử dụng quy trình Sysprep/generalization do Alibaba Cloud và Microsoft hướng dẫn khi tạo image phân phối. Image cần được boot test trên **loại ECS thực tế** dự định triển khai, không chỉ kiểm thử trên máy build ban đầu.

## 5. Chuẩn bị máy ECS build riêng

Tạo một ECS tạm trong tài khoản/build environment được phép. Không chọn máy Production đang chứa giao dịch thật làm nguồn image nếu có thể tránh.

### 5.1. Các bước dựng nguồn

1. Chọn public image OS chính thức, còn trong vòng đời hỗ trợ; pin image/version được phê duyệt.
2. Chọn instance type, VPC/vSwitch và Security Group đủ chặt; chỉ mở kết nối quản trị cần thiết.
3. Gắn RAM Role chỉ đủ quyền truy cập package, artifact và hệ thống kiểm tra cần thiết; không cấp toàn quyền account.
4. Cài cập nhật OS, runtime, agent và cấu hình audit bằng script/IaC có version.
5. Kiểm tra dịch vụ, application readiness và khả năng kết nối với tài nguyên lab.
6. Lưu manifest package, kết quả scan, thời điểm build và commit/release ID của mã cấu hình.

Ví dụ các bước xác nhận **chỉ đọc** trên Linux build host:

```bash
cat /etc/os-release
uname -r
java -version
lsblk -f
df -h
systemctl is-system-running
```

Nếu `java` chưa được cài, `java -version` thất bại là dấu hiệu cần khắc phục trước khi tạo image. Nếu một dịch vụ optional không có trên OS thì không coi thiếu dịch vụ đó là lỗi; build pipeline phải biết phần mềm nào bắt buộc.

### 5.2. Không mang dữ liệu máy nguồn sang image phát hành

Trước khi chụp:

- Gỡ AccessKey, private keys, token, credentials của CI/CD và các tài khoản thử nghiệm khỏi filesystem và log.
- Kiểm tra `.env`, cấu hình cloud CLI, kubeconfig, SSH keys, lịch sử lệnh và dữ liệu package caching theo chính sách.
- Không bake password mặc định, credential Production hoặc file customer data vào system/data disk.
- Chuẩn hóa machine identity, hostname, SSH host keys, cloud-init state, lease/network config theo đúng hướng dẫn OS.
- Kiểm tra `/etc/fstab` và UUID thiết bị để ECS mới không bị kẹt boot khi data disk có cấu trúc khác.
- Dừng tiến trình ghi dữ liệu hoặc tạo sự nhất quán cần thiết trước snapshot nếu máy nguồn đang thay đổi.

**Không xóa hàng loạt file OS bằng một script mẫu không hiểu tác động.** Một lệnh generalization sai có thể làm custom image không khởi động. Ưu tiên quy trình được OS/vendor hỗ trợ và xác minh bằng máy mới. Scan credential là một lớp kiểm tra, không thay thế review toàn bộ cấu hình và dữ liệu đã đưa vào image.

## 6. Tạo custom image từ ECS

### 6.1. Quy trình console

Theo tài liệu ECS **Create a custom image from an instance**:

1. Mở **ECS Console → Instances**, chọn đúng Region/resource group của máy build.
2. Mở instance nguồn rồi chọn **All Operations → Create Custom Image**.
3. Nhập tên image có version và mô tả ngắn về nguồn build; gắn tag theo chính sách khi cần.
4. Bật **Check After Creation** nếu chức năng hỗ trợ; tài liệu hiện hành cho biết tùy chọn này được chọn mặc định.
5. Tạo image; tránh stop/start/restart máy nguồn trong khi image đang được tạo vì có thể làm tác vụ lỗi.
6. Mở **ECS → Images → Custom Images**, chờ trạng thái **Available** và kiểm tra kết quả Image Check.
7. Chỉ sau khi Available và Image Check/boot test đạt mới đánh dấu phiên bản là ứng viên phát hành.

Alibaba Cloud chụp system disk và các cloud data disk có liên quan của ECS nguồn để tạo image. Để cải thiện tính nhất quán, có thể **dừng máy nguồn trước khi bắt đầu tạo image**, theo phương án cho phép của workload; máy build tạm là nơi phù hợp để làm điều đó.

**Giới hạn cần nhớ:** một số loại ECS dùng local SSD (chẳng hạn họ i-series theo tài liệu) không hỗ trợ tạo image từ instance theo cách này. Không mặc định mọi disk/device đều có thể được sao chép thành image.

### 6.2. Tạo image bằng Alibaba Cloud CLI

Ví dụ từ tài liệu ECS CLI:

```bash
# Chạy trên môi trường lab đã cấu hình Alibaba Cloud CLI và quyền RAM phù hợp.
# Thay các ID ví dụ bằng ECS thực tế của tài khoản được phép.
aliyun ecs CreateImage \
  --RegionId cn-hangzhou \
  --InstanceId i-bp1EXAMPLE \
  --ImageName orders-java-base-v3 \
  --Description "Golden image for Orders Java baseline"
```

CLI trả về `ImageId` và `RequestId` khi API nhận yêu cầu, **không đồng nghĩa image đã Available**. Tiếp tục theo dõi trạng thái image và kết quả Image Check bằng console/API, sau đó tạo ECS thử nghiệm. Region, InstanceId và ImageName ở ví dụ là placeholder; không copy để chạy trên Production.

IAM/RAM cho tài khoản build cần quyền liên quan đến `ecs:CreateImage`, snapshot và truy vấn resource; nếu tổ chức bắt buộc tag khi tạo image thì yêu cầu tạo phải có tag hợp lệ. Nên quản lý quyền bằng custom RAM policy thay vì để pipeline chạy bằng AccessKey tài khoản gốc.

### 6.3. Image Builder và OOS cho pipeline tái lập

Làm thủ công phù hợp lab nhưng khó mở rộng. Với Production, cân nhắc:

- **ECS Image Builder:** định nghĩa image template gồm source image, các component build/validation và phân phối đến Region phù hợp; có service-linked role và quyền riêng.
- **CloudOps Orchestration Service (OOS):** chạy quy trình cập nhật/tạo image bằng template, máy tạm và tác vụ quản lý lifecycle, ví dụ làm mới OS/package theo chính sách.
- **Packer + IaC/CI:** xây dựng image có version cùng hệ thống kiểm tra đang sử dụng, nếu tổ chức có pipeline phù hợp.

Mẫu pipeline **mang tính mô tả**, không phải schema JSON/YAML để gửi trực tiếp cho ECS API:

```yaml
pipeline: orders-golden-image
source: pinned-public-image-id
stages:
  - provision-temporary-build-ecs
  - patch-os-and-install-runtime
  - apply-hardening-and-observability-agents
  - run-functional-and-security-scans
  - scrub-secrets-and-generalize-machine-identity
  - stop-or-quiesce-build-host
  - create-custom-image
  - wait-for-image-available-and-check-result
  - launch-fresh-ecs-from-image
  - run-boot-smoke-network-and-deny-tests
  - approve-and-publish-image-id
  - release-temporary-build-resources
```

Quy trình tự động phải có bước **fail closed**: nếu scan, boot test hay smoke test thất bại thì không xuất bản image và không tự thay máy Production.

## 7. Xác minh image bằng một ECS hoàn toàn mới

Tác vụ `CreateImage` thành công mới chứng minh đã tạo được artifact; bài kiểm tra quan trọng là khởi động **một ECS mới từ artifact đó**.

### 7.1. Nghiệm thu kỹ thuật

| Bước | Cách kiểm tra | Kết quả cần đạt |
| --- | --- | --- |
| Image status | Console/API `DescribeImages` | `Available`, đúng Image ID và Region |
| Image Check | Kiểm tra kết quả tự động nếu bật | Không còn lỗi cản trở boot/tạo ECS |
| Tạo máy mới | Chọn Custom Image có Image ID cụ thể, VPC và vSwitch lab | ECS mới tạo/khởi động thành công |
| Boot | Xem system log, serial console, cloud-init | OS boot hoàn chỉnh, không chờ disk không tồn tại |
| Identity | Xác nhận hostname, machine-id, SSH keys/credential | Không kế thừa danh tính/secret của build host |
| Network | Private IP, DNS, route, Security Group | Khớp cấu hình của lần tạo ECS mới |
| IAM | RAM Role/STS và app permissions | Chỉ gọi được API OSS/RDS được phép |
| Application | `/ready`, smoke test nghiệp vụ | HTTP/logic đúng, service tự chạy sau reboot |
| Observability | Log, agent, metric và tag | Dữ liệu về đúng account/môi trường |
| Cost/security | Scan file/port/OS baseline | Không có dữ liệu bí mật hoặc cổng public ngoài yêu cầu |

Một số lệnh xác minh trên ECS **mới**:

```bash
cat /etc/os-release
hostnamectl
ip -br address
lsblk -f
systemctl is-active orders-api
curl -fsS http://127.0.0.1:8080/ready
```

Tên service `orders-api` và cổng `8080` là ví dụ; thay bằng service thật. Nếu ECS dùng cloud-init, có thể kiểm tra `cloud-init status --wait` khi công cụ được cài, nhưng tránh dùng một trạng thái “done” của cloud-init để thay thế smoke test ứng dụng.

### 7.2. Tách điều kiện “máy boot được” và “được nhận traffic”

Máy có thể boot thành công nhưng ứng dụng không đọc được secret hoặc không kết nối DB. Không đăng ký vào server group hoặc mở traffic chỉ vì ECS chuyển sang `Running`. Quy trình cần chờ:

```text
ECS Running
  -> cloud-init / user data hoàn tất
  -> agents đăng ký và app khởi động
  -> /ready thành công
  -> ALB health check healthy
  -> mới tăng traffic/đưa vào pool
```

Nếu Image Check báo lỗi boot hoặc vấn đề hệ thống, xử lý trên nguồn image, build lại và thử lại. OOS có mẫu repair image cho một số tình huống, nhưng vẫn phải kiểm thử ECS mới trước khi publish.

## 8. Các phương án triển khai lại máy chủ

Không phải mọi thao tác “đổi image” đều là cùng một phương án. Cần phân biệt rõ tác động đến ID, disk, IP và downtime:

| Phương án | Máy mới hay máy cũ? | Mô hình sử dụng | Điểm cần thận trọng |
| --- | --- | --- | --- |
| **Tạo ECS mới từ custom image** | ECS mới, instance ID mới | Lab, blue/green, thay máy thủ công | Phải cấu hình VPC, SG, RAM Role, LB, disk |
| **Thay thế ECS qua Auto Scaling Instance Refresh** | Tạo ECS mới rồi thay dần máy cũ | Scaling group ECS-type cần rollout version | Desired capacity, health checks, AZ, rollback và cost |
| **Auto Scaling Rolling Update — Update Image** | Cập nhật image các instance đang chạy theo batch, có restart | Khi chấp nhận thao tác tại chỗ theo chức năng OOS | Phân biệt disk/state và khả năng downtime; template đang dùng có thể cần cập nhật riêng |
| **Thay system disk / Reinitialize disk** | Thao tác trên instance/disk hiện hữu theo chức năng được hỗ trợ | Khôi phục OS tại chỗ trong những trường hợp cụ thể | Có thể phá hủy dữ liệu trên system disk, cần backup và downtime |
| **Chạy script/config management tại chỗ** | Giữ ECS, chỉnh filesystem/runtime | Thay đổi nhỏ, emergency maintenance | Configuration drift, khó rollback đồng nhất |

**Khuyến nghị cho ứng dụng stateless:** tạo ECS mới từ image chuẩn rồi thay máy cũ theo từng đợt sau health check. Không sử dụng thao tác đổi system disk như một cách thay image “không mất dữ liệu” khi chưa xác định rõ ảnh hưởng đến disk, ứng dụng và những dịch vụ phụ thuộc.

## 9. Triển khai blue/green thủ công với ALB

Áp dụng khi chưa dùng Auto Scaling hoặc cần minh họa quy trình rollout cụ thể. **Blue** là ECS chạy image N; **Green** là ECS chạy image N+1.

### 9.1. Trình tự triển khai

1. **Chốt điểm khôi phục:** dữ liệu nghiệp vụ, cấu hình ALB, image N, server group hiện tại, listener, certificate và danh sách ECS Blue.
2. **Tạo Green:** từ Image ID N+1, cấu hình ECS ở cả AZ A/B với VPC/vSwitch, SG, RAM Role, user data riêng môi trường.
3. **Bootstrap và nghiệm thu:** kiểm tra instance boot, app ready, dependency, TLS/HTTP và permission; chưa mở traffic.
4. **Đăng ký Green:** thêm vào server group mới hoặc cùng server group theo chiến lược; chờ health check `Healthy` với trọng số/route được kiểm soát.
5. **Canary:** đưa một phần request sang Green nếu rule/edition hỗ trợ weighted forwarding; xem metric HTTP thực tế, không chỉ trạng thái instance.
6. **Mở rộng:** tăng traffic Green theo từng mốc, đảm bảo mỗi AZ vẫn có backend đủ tải và Blue còn sẵn để rollback.
7. **Drain Blue:** ngừng cấp request mới, cho kết nối đang chạy hoàn tất theo chính sách draining; chỉ giải phóng ECS Blue sau thời gian chờ/phê duyệt.
8. **Đóng đợt:** ghi image/version mapping, metric sau rollout, cấu hình cuối và lịch xóa tài nguyên tạm.

```mermaid
flowchart TD
    A["Build & approve Image N+1"] --> B["Create Green ECS (AZ A + AZ B)"]
    B --> C["Boot and smoke tests"]
    C --> D{"All tests pass?"}
    D -->|No| E["Discard Green; keep Blue serving"]
    D -->|Yes| F["ALB health check then canary"]
    F --> G{"Error/latency within thresholds?"}
    G -->|No| H["Route back to Blue; investigate"]
    G -->|Yes| I["Increase Green traffic"]
    I --> J["Drain Blue and retain rollback window"]
    J --> K["Approve release and decommission Blue"]
```

### 9.2. Giữ nguyên hostname khi thay máy

Khi dùng ALB, `orders.example.com` thường trỏ vào **DNS name của ALB**, còn ECS là backend trong server group. Chỉ thay ECS/server group phía sau ALB thì không cần đổi CNAME công cộng. Điều này giúp tránh phụ thuộc TTL/cache DNS khi chuyển phiên bản trong cùng điểm vào.

Đừng gắn một public IP cố định của ECS cũ vào ứng dụng nếu kiến trúc có thể dùng ALB: khi tạo ECS mới, private/public IP và instance ID thường thay đổi. Với những dịch vụ yêu cầu địa chỉ cố định, cần thiết kế EIP/ENI/DNS/connection draining riêng và kiểm tra sự hỗ trợ trước khi chuyển.

### 9.3. Dữ liệu khi Blue và Green cùng hoạt động

Hai phiên bản ứng dụng có thể cùng ghi RDS, xử lý queue và sinh sự kiện. Vì vậy:

- Dùng migration database **backward-compatible** trong giai đoạn song song.
- Thiết kế idempotency, retry và thứ tự sự kiện để tránh tạo đơn hàng hoặc thanh toán trùng.
- Không lưu session/file upload độc nhất trên disk của Blue; chuyển sang dữ liệu dùng chung với quyền phù hợp.
- Nếu có cronjob/worker chạy trên cả hai màu, xác định cơ chế chỉ một leader xử lý hoặc dùng hàng đợi/lock đúng cách.
- Rollback application không có nghĩa rollback dữ liệu đã được ghi trong thời gian chạy Green.

## 10. Auto Scaling Instance Refresh cho nhóm ECS

Với một **ECS-type scaling group** đang quản lý nhiều ECS, Alibaba Cloud hỗ trợ **Instance Refresh**: tạo instance từ cấu hình hoặc image mục tiêu rồi thay dần instance cũ. Theo tài liệu cập nhật năm 2026, đây là cơ chế **replace instances**, khác **Rolling Update** cập nhật image tại chỗ.

### 10.1. Chuẩn bị cấu hình mục tiêu

Giả sử scaling group có:

```text
Scaling Group: orders-prod-asg
Desired Capacity: 6
Minimum Capacity: 4
AZ A / AZ B: được khai báo qua vSwitch tương ứng
Current Image: orders-base-v3 (ImageId A)
Target Image:  orders-base-v4 (ImageId B)
ALB server group: orders-api
```

**Trước khi refresh:**

1. Kiểm tra Image B `Available`, boot test, security test và app readiness đạt.
2. Nếu scaling group dùng **scaling configuration**, tạo cấu hình mới tham chiếu Image B; không chỉ sửa tùy tiện cấu hình cũ vì cần so sánh/rollback.
3. Nếu dùng **launch template**, tạo version mới có Image B và các thuộc tính phù hợp; xác nhận scaling group trỏ đúng version mục tiêu.
4. Kiểm tra cấu hình vSwitch của ít nhất hai AZ, sức chứa IP, quota ECS và khả năng scale-out.
5. Kiểm tra kết nối với ALB/server group và health check; không để máy mới nhận request trước khi application ready.
6. Xác định minimum healthy capacity, tỷ lệ min/max trong quá trình làm mới và giới hạn chi phí instance tạm thời.

### 10.2. Chạy refresh

Trong Auto Scaling Console, mở scaling group, chuyển tới **Instance Refresh**, chọn image/cấu hình hoặc launch template version mục tiêu, chọn phương pháp thực hiện, kiểm tra policy rồi **Start Refresh**.

Theo tài liệu, Instance Refresh có thể tạm thời khiến số instance cao hơn hoặc thấp hơn desired capacity tùy chính sách; khi tạo máy mới, các máy cũ được release dần sau khi máy mới sẵn sàng. Các hoạt động scale-out vẫn có thể chạy trong quá trình refresh. **Điều này không bảo đảm một rollout luôn không có downtime** nếu application health, database, capacity hoặc drain không được thiết kế đúng.

Ví dụ thông số thảo luận:

| Thuộc tính | Giá trị minh họa | Rủi ro cần đánh giá |
| --- | --- | --- |
| Desired capacity | 6 ECS | AZ còn lại có gánh được tải khi mất một AZ không? |
| Max capacity | 9 ECS | Quota/IP và phí tạm trong khi tạo replacement |
| Min capacity / healthy policy | Duy trì ít nhất mức đủ tải | Không release quá nhiều ECS cùng đợt |
| Target image | `orders-base-v4` | Có đúng Image ID và Region? |
| Instance warmup / health | Đủ để app/agent khởi động | ECS Running có trước app Ready |
| Rollback condition | Ngưỡng lỗi, latency, timeout đã phê duyệt | Có dữ liệu đo và người phê duyệt |

Các con số là giả định, không phải API fields hoặc mặc định của Auto Scaling; giá trị Min/Max trong màn hình refresh phải áp theo tài liệu chức năng hiện hành.

### 10.3. Pause, cancel và roll back không giống nhau

Theo tài liệu **Auto Scaling: Instance refresh**:

- **Pause:** tạm dừng quá trình điều phối refresh; một instance đang khởi tạo vẫn có thể tiếp tục hoàn thành bước đang làm.
- **Resume:** tiếp tục quy trình từ trạng thái đã tạm dừng.
- **Cancel:** dừng nhiệm vụ; **không tự hoàn tác** các máy đã được thay trong quá trình refresh hoặc scale-out.
- **Roll Back:** kích hoạt quy trình quay về cấu hình/image trước theo chức năng hỗ trợ; vẫn cần kiểm tra kết quả cuối và tính tương thích dữ liệu.

Đừng xem **Cancel = Roll Back**. Một scaling group bị hủy refresh giữa chừng có thể đang chứa **hai phiên bản image**; phải lập bảng instance ID → Image ID trước khi đóng sự cố.

### 10.4. Instance Refresh khác Rolling Update

| Đặc điểm | Instance Refresh | Rolling Update — Update Image |
| --- | --- | --- |
| Cách triển khai | Tạo ECS mới và lần lượt thay ECS cũ | Cập nhật image trên ECS đang in-service theo batch, có restart |
| Instance identity | Instance ID mới khi thay thế | Tác động đến instance hiện có |
| Tác động lên disk/state | Cần di trú/ngoại hóa state trước khi thay máy | Cần kiểm tra kỹ việc thay system disk và dữ liệu hiện hữu |
| Phù hợp | Immutable infrastructure, stateless app | Trường hợp cần cập nhật tại chỗ theo OOS/Auto Scaling |
| Khả năng rollback | Qua chức năng refresh và image/config trước | Qua cơ chế rollback/upgrade được hỗ trợ, có downtime riêng |
| Lưu ý launch template | Tạo version mới và áp vào scaling group | Theo tài liệu, rolling image update **không** tự sửa launch template; phải cập nhật thủ công |

Không dùng Rolling Update cho hệ thống chứa dữ liệu đơn lẻ trên system disk nếu không có backup/khả năng khôi phục. Với Production, cần xem chính xác semantics của tác vụ tại thời điểm thao tác và thử trên nhóm lab tương đương.

## 11. Khi chỉ có một ECS: tái triển khai thế nào?

Một ứng dụng chưa có ALB/Auto Scaling khó thực hiện zero-downtime replacement. Có thể dùng cách sau:

1. Tạo bản sao lưu dữ liệu/đĩa cần thiết và chốt hiện trạng DNS/EIP.
2. Tạo ECS mới từ Image B, cùng VPC hoặc mạng phù hợp; không can thiệp vào ECS cũ.
3. Cấu hình Security Group, RAM Role và app endpoints; cấp hostname, SSH credentials mới.
4. Kiểm tra HTTP(S), kết nối DB, log, permission và dữ liệu.
5. Chuyển đường vào từ ECS cũ sang ECS mới bằng **ALB** nếu có, hoặc thay EIP/DNS theo cơ chế được hỗ trợ và có kế hoạch TTL/rollback.
6. Giữ ECS cũ tạm thời để rollback, rồi mới dọn máy sau khi đã có bằng chứng ổn định.

Nếu chọn cập nhật hệ điều hành tại chỗ bằng thay system disk hoặc reinitialize, đó là **một loại tác vụ khác**: phải kiểm tra downtime, backup và chính xác nội dung nào bị ghi đè. Không kết luận thao tác đổi image sẽ tự giữ dữ liệu trong system disk cũ.

Nếu máy chứa database tự quản lý, nên thiết kế chuyển dữ liệu hoặc replica theo cơ chế của database, thay vì đơn giản chụp custom image tại thời điểm database đang ghi và coi đó là bản DR hoàn chỉnh.

## 12. Quản lý phiên bản, phát hành và rollback image

Một quy trình phát hành đáng tin cậy cần **image release manifest**. Ví dụ:

```yaml
# Chỉ là metadata minh họa để lưu trong hệ thống quản lý phiên bản.
release: orders-api-2026.11.29
region: cn-hangzhou
image:
  id: m-example-image-v4
  version: orders-base-v4
  source_os: Alibaba-Cloud-Linux
  build_revision: git-commit-example
  security_scan: passed
  boot_test: passed
deployment:
  strategy: instance-refresh
  previous_image_id: m-example-image-v3
  target_scaling_group: orders-prod-asg
  rollback_owner: platform-oncall
  application_smoke_test: passed
```

Các `ImageId` ở đây là placeholder, không phải mã tài nguyên thực và YAML không phải API schema.

### 12.1. Version và Image Family

ECS có cơ chế **Image Family** để nhóm các custom image liên quan; ở một số lệnh tạo ECS, có thể chọn image `Available` mới nhất trong family. Điều đó thuận tiện cho Dev nhưng có thể gây bất ngờ nếu Auto Scaling tạo máy mới ngay sau khi phát hành image chưa được phê duyệt. Với Production, pin Image ID hoặc quản lý việc promote version và hành vi chọn image bằng quy trình rõ ràng.

**Deprecate một image không đổi OS của ECS đã tạo từ image đó.** Để nâng cấp các máy đang chạy cần thực hiện rollout/refresh, và để rollback phải đưa Image ID trước vào cấu hình tạo máy hoặc thay thế instance tương ứng.

### 12.2. Nguyên tắc rollback

Rollback an toàn cần:

- Giữ Image N và manifest/launch template/scaling configuration N còn dùng được.
- Duy trì snapshot/backup phù hợp với retention và quyền dùng image.
- Tách rollback application khỏi rollback database và từ chối schema migration không tương thích ngược khi chưa có kế hoạch.
- Lưu thông tin về những ECS đã được thay, đang khởi tạo hoặc còn ở phiên bản mới.
- Có ngưỡng lỗi, người phê duyệt, thời gian quyết định và runbook chạy trong điều kiện hệ thống đang chịu tải.

**Không xóa ngay Image N** khi phát hành N+1; nhưng cũng không giữ mọi snapshot vô hạn nếu không có giá trị phục hồi. Tính retention theo yêu cầu SLO, DR, kiểm toán và phí storage.

## 13. Bảo mật và phân quyền trong toàn bộ vòng đời

| Hoạt động | Quyền/tài nguyên liên quan | Nguy cơ cần chặn |
| --- | --- | --- |
| Tạo ECS build | ECS, VPC, disk, SG | Instance public không cần thiết, cấu hình sai |
| Cài phần mềm | OSS/artifact repo, package mirror | Supply-chain tampering và package không kiểm duyệt |
| Tạo custom image | `ecs:CreateImage`, snapshot và Describe liên quan | Tạo image chứa secret; image không có tag truy vết |
| Kiểm thử | Tạo ECS lab, gắn RAM Role, network | Test nhầm Production hoặc dùng quyền quá rộng |
| Chia sẻ image | ECS image share/Resource Sharing | Phân phối image có credential/dữ liệu cá nhân |
| Triển khai | ECS RunInstances/launch template, Auto Scaling, ALB | Scale nhầm Image ID hoặc quyền mở rộng mạng |
| Rollback | Điều chỉnh rollout, route, scaling config | Thay nhầm server group hoặc tạo bản image cũ dễ bị khai thác |
| Dọn tài nguyên | ECS/image/snapshot | Xóa image còn phụ thuộc, hoặc giữ snapshot tốn phí |

Nên tách **builder role**, **image approver**, **deployer role** và **security auditor**. Dùng RAM Role với STS cho pipeline khi được hỗ trợ, tránh AccessKey dài hạn hardcode. Hạn chế tài khoản nào có thể gọi CreateImage, ModifyImageSharePermission hoặc thay đổi launch template Production.

Snapshot và image chứa filesystem nên phải xem chúng là **artifact nhạy cảm**, tương đương dữ liệu hệ thống được sao chép. Bật mã hóa disk/image theo năng lực ECS/KMS được tổ chức phê duyệt, quản lý khóa và quyền dùng khóa, không mặc định image mã hóa có thể chia sẻ và copy ở mọi Region.

## 14. Quan sát và kiểm soát chi phí khi thay máy

### 14.1. Những tín hiệu cần theo dõi

| Nhóm metric | Điều cần quan sát | Ý nghĩa |
| --- | --- | --- |
| Build pipeline | Thời gian tạo ECS/image, tỉ lệ task thất bại | Đánh giá tính lặp lại |
| Image | Status Available, Image Check, snapshot size | Ngăn publish artifact lỗi |
| ECS mới | Boot time, cloud-init, service startup | Tính sẵn sàng ứng dụng |
| ALB | Healthy backend count, 5xx, latency p95/p99, request rate | Phát hiện rollout lỗi |
| Auto Scaling | Refresh state, số instance theo Image ID, healthy capacity | Không để nhóm pha trộn version ngoài ý muốn |
| Database | Connection error, latency, lock, failover | Xác nhận tính ổn định nghiệp vụ |
| Ứng dụng | Đặt hàng thành công, lỗi thanh toán, queue lag | Chất lượng end-to-end |
| Security | CVE, secret scan, key dùng sai, audit log | Giám sát rủi ro image |
| Chi phí | Build ECS, máy cũ/mới chạy song song, disk, snapshot | Tránh phát sinh phí không cần thiết |

Thiết lập **go/no-go** theo số liệu có thể quan sát, ví dụ “tỷ lệ 5xx không vượt ngưỡng do dịch vụ phê duyệt trong một cửa sổ quan sát”, “ít nhất N backend khỏe ở mỗi AZ”, và “giao dịch đặt hàng mẫu hoàn tất”. N không phải mặc định của Alibaba Cloud; được xác định bằng load test và nhu cầu kinh doanh.

### 14.2. Chi phí dễ bị bỏ quên

- ECS **build tạm** và disk khi chưa release.
- Snapshot được tạo khi xây custom image; storage có thể tiếp tục tính phí **khi máy nguồn đã xóa**.
- ECS **cũ và mới chạy song song** khi blue/green hoặc Instance Refresh (có thể làm số instance vượt desired capacity tạm thời).
- Data disk/image lớn khiến snapshot, copy inter-Region và bootstrap tăng chi phí.
- License OS thương mại từ nguồn image, phí mạng/EIP, ALB, SLS/CloudMonitor hoặc dịch vụ bảo mật.

Theo tài liệu ECS, snapshot liên quan tới image không được xóa trực tiếp khi image vẫn tham chiếu. Muốn dọn phải đánh giá phụ thuộc rồi xóa image theo quy trình; đừng xóa hàng loạt image trước khi kiểm tra Auto Scaling, launch template và nhu cầu DR.

## 15. Lỗi thường gặp và cách điều tra

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| CreateImage báo lỗi | ECS local SSD không hỗ trợ, thiếu quyền snapshot/tag, disk lỗi, instance bị thao tác trong lúc chụp | Xem request ID/log, loại instance và quyền RAM |
| Image Available nhưng ECS mới không boot | `fstab` sai, boot mode/driver không phù hợp, generalization hỏng | Chạy Image Check/boot test, kiểm tra serial log và build lại |
| ECS mới có hostname/SSH key giống nguồn | Chưa làm sạch machine identity | Generalize theo OS, không phát hành phiên bản lỗi |
| ECS mới chạy nhưng không vào ALB | Chưa đăng ký target, readiness fail, SG chặn probe | Xem server group, health check, security controls |
| Các máy mới không truy cập OSS/RDS | Không cấu hình role/network/endpoint khi tạo ECS | Xác minh RAM Role, policy và route của môi trường đích |
| Auto Scaling tạo máy mới vẫn dùng image cũ | Chưa đổi active scaling config/launch template version | Kiểm tra cấu hình mục tiêu và Image ID trên máy mới |
| Instance Refresh đang chạy nhưng app lỗi | Boot thành công nhưng chưa ready, warmup ngắn, thiếu capacity AZ | Pause/rollback theo quy trình, kiểm tra app+LB metrics |
| Hủy refresh mà nhóm có hai version | Cancel không hoàn tác máy đã thay | Kiểm tra inventory và khôi phục desired configuration |
| Rolling Update làm gián đoạn dịch vụ | Image update tác động instance đang chạy và restart | Ưu tiên instance replacement cho workload stateless nếu phù hợp |
| Rollback image không khôi phục được đơn hàng | Schema/dữ liệu đã thay đổi hoặc transaction chưa đồng bộ | Dùng kế hoạch app+data rollback, không chỉ thay Image ID |
| Chi phí snapshot vẫn tăng sau khi xóa build ECS | Image và snapshot của image còn tồn tại | Kiểm tra retention và dependency trước khi xóa |
| Tạo máy không đúng AZ | Scaling group/vSwitch/capacity đặt chưa phù hợp | Kiểm tra placement, quota, IP và Auto Scaling strategy |

### 15.1. Chuỗi chẩn đoán từ image đến request

```text
Image Source / Build Artifact
   -> Custom Image Available?
   -> ECS mới boot thành công?
   -> User Data / cloud-init thành công?
   -> App /ready trả kết quả đúng?
   -> ALB target Healthy?
   -> Request thực tế thành công?
   -> DB/OSS/queue đúng quyền và nhất quán?
```

Thu thập `Account ID`, `Region`, `Image ID`, `Instance ID`, `Scaling Group ID`, task/Request ID, trạng thái ALB và thời điểm. Không gộp lỗi quota, DNS, RAM, network hay ứng dụng thành kết luận “image lỗi” khi chưa xác định tầng phát sinh.

## 16. Bài thực hành: từ máy chuẩn đến rollout image mới

### 16.1. Bối cảnh

Ứng dụng Orders chạy trên một ALB và nhóm ECS ở hai AZ, sử dụng RDS làm nguồn dữ liệu giao dịch. Nhóm muốn nâng từ image `orders-base-v3` sang `orders-base-v4`, bao gồm cập nhật runtime Java và agent, không thay hostname public và không làm mất dữ liệu.

Mọi thao tác tạo/xóa ECS hoặc refresh phải thực hiện trong **lab được phép**. Nếu không có quota hoặc ngân sách, có thể dùng cấu hình giả lập, thiết kế runbook và log/metric mô phỏng, nhưng phải ghi rõ chưa có kiểm thử thực tế.

### 16.2. Nhiệm vụ

1. **Khảo sát:** lập danh mục ECS, AZ, VPC/vSwitch, ALB/server group, RDS, Image ID, RAM Role và dữ liệu đang lưu trên local/system disk.
2. **Định nghĩa image:** chọn OS còn hỗ trợ, architecture, JDK version, agent và các điều kiện bảo mật. Ghi rõ dữ liệu/secret không được đưa vào image.
3. **Build:** tạo ECS build lab từ public/base image; cài cấu hình; chạy kiểm tra, làm sạch định danh và tạo custom image mới.
4. **Xác minh artifact:** chờ Image ID `Available`, kiểm tra kết quả Image Check, lưu manifest và kết quả scan.
5. **Boot test:** tạo ECS khác từ image mới, dùng SSH credentials/RAM Role mới, kiểm tra boot/network, `/ready`, log và API OSS/RDS được phép.
6. **Thay máy thủ công:** tạo Blue/Green server groups hoặc quy trình quản lý target phù hợp, chuyển traffic từng mốc và theo dõi lỗi/latency.
7. **Auto Scaling:** mô tả hoặc thử Instance Refresh trên ECS-type scaling group bằng image/config version mới; nêu minimum healthy capacity và tình huống rollback.
8. **Tình huống lỗi:** gây lỗi readiness trên một ECS mới trong lab, quan sát ALB không đưa request mới vào target không khỏe; thử pause/rollback theo khả năng lab.
9. **Dữ liệu:** mô tả ứng dụng cũ/mới dùng chung RDS thế nào và giải pháp để migration dữ liệu tương thích ngược.
10. **Chi phí:** tính máy build, snapshot, ECS Blue/Green chạy song song, disk và các phí phụ trợ; lập kế hoạch giải phóng tài nguyên.

### 16.3. Ma trận nghiệm thu

| Test | Thao tác | Tiêu chí đạt |
| --- | --- | --- |
| T01 | Tạo image từ ECS build lab | Custom image Available, có Image ID và build manifest |
| T02 | Image Check + ECS boot test | Máy mới boot được, không lỗi disk/driver/boot |
| T03 | Kiểm tra secret và machine identity | Không có khóa/secret/hostname cố định từ build host |
| T04 | Kiểm tra `orders-api` và `/ready` | Trả healthy, đúng Java/runtime version |
| T05 | Đăng ký Green vào ALB | Chỉ backend Healthy nhận request theo policy |
| T06 | Chuyển từng đợt traffic Blue→Green | HTTP/metric nghiệp vụ trong ngưỡng SLO |
| T07 | Làm hỏng một backend Green (lab) | Target unhealthy bị loại, Blue/Green khỏe tiếp tục nhận traffic |
| T08 | Instance Refresh thử nghiệm | ECS mới dùng Image B, AZ/target/count đúng chính sách |
| T09 | Dừng/cancel rồi rollback thử nghiệm | Xác nhận không nhầm Cancel với Roll Back; inventory image đồng nhất sau xử lý |
| T10 | Dọn image/máy tạm sau nghiệm thu | Không xóa bản phục hồi, không giữ snapshot/compute ngoài retention |

### 16.4. Mẫu runbook ngắn

| Giai đoạn | Thao tác | Người phụ trách | Điều kiện qua bước |
| --- | --- | --- | --- |
| Preflight | Chốt Image A, Image B, dữ liệu, quota, dashboard | Platform + SRE | Có approval và rollback plan |
| Build & Validate | Image Builder/OOS, Image Check, ECS mới smoke test | Platform | Artifact + test PASS |
| Staging | Cập nhật ECS Staging bằng Image B | App team | API, DB, auth, latency PASS |
| Canary | Chuyển lưu lượng nhỏ sang Green | SRE | Không vượt ngưỡng lỗi |
| Rollout | Tăng tỷ lệ hoặc chạy Instance Refresh | SRE/Platform | Healthy capacity đủ tại từng AZ |
| Decision | Theo dõi metric, quyết định giữ hay rollback | Incident lead | Có bằng chứng go/no-go |
| Cleanup | Drain máy cũ, quản lý snapshot và release tạm | Platform/FinOps | Không còn phụ thuộc ngoài rollback window |

**Đầu ra cần nộp:** sơ đồ build/redeployment, source image/target Image ID mapping, manifest, checklist secret scan, log Image Check, boot/smoke tests, cấu hình ALB/Auto Scaling, báo cáo SLO và chi phí, biên bản rollback.

## 17. Checklist trước khi áp dụng Production

- [ ] Image được tạo từ nguồn OS có hỗ trợ, đúng Region, architecture, boot mode và instance family.
- [ ] Build pipeline có version, owner, manifest, cấu hình tái lập và security scan.
- [ ] Không còn AccessKey, secret, SSH private key, customer data, machine identity cần loại bỏ.
- [ ] Image `Available`, Image Check và ECS **mới** boot/smoke test đều đạt.
- [ ] Ứng dụng lấy secret và cấu hình môi trường qua RAM Role/STS hoặc cơ chế bảo mật tương đương, không bake trong image.
- [ ] VPC/vSwitch, Security Group, ALB, RDS, OSS và quyền triển khai được cấu hình ngoài image.
- [ ] Có ít nhất hai AZ cho workload cần HA; capacity còn lại đủ tải khi rollout và khi AZ lỗi.
- [ ] Quy trình blue/green, drain, timeout và request/state handling được kiểm thử.
- [ ] Auto Scaling dùng đúng Image ID hoặc launch template/scaling config version; hiểu khác biệt Instance Refresh và Rolling Update.
- [ ] Có image/config N để rollback, kế hoạch tương thích database và lịch giữ ECS cũ.
- [ ] Có metrics, logs, alert và ngưỡng rollback nghiệp vụ, không chỉ nhìn ECS `Running`.
- [ ] Có kế hoạch dọn ECS build, snapshot/image không còn dùng và kiểm soát phí license/network.

## 18. Tài liệu Alibaba Cloud tham khảo

Các tài liệu chính thức nên đối chiếu với Region, version và quyền tài khoản đang sử dụng:

- [ECS — Create a custom image from an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-custom-image-from-an-instance) — chụp cloud disks, Image Check, trạng thái Available, tính nhất quán dữ liệu và billing snapshot.
- [ECS — Create an instance from a custom or shared image](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-ecs-instance-by-using-a-custom-image) — tạo ECS mới, ImageId và giới hạn Region.
- [ECS — Create an image template and run an image building task](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-image-template) — Image Builder, components và phân phối phiên bản.
- [ECS — Use OOS to update a custom image](https://www.alibabacloud.com/help/en/ecs/user-guide/update-a-custom-image) — build máy tạm và làm mới custom image.
- [ECS — Custom images overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-36) — nguồn tạo, copy, share và lifecycle.
- [ECS — Manage instances via Alibaba Cloud CLI](https://www.alibabacloud.com/help/en/ecs/developer-reference/create-and-manage-an-ecs-instance-by-using-cli-commands/) — ví dụ CreateImage/RunInstances.
- [Auto Scaling — Instance refresh](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-refresh) — thay máy theo batch, pause, cancel và rollback.
- [Auto Scaling — Rolling update](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/rolling-update) — cập nhật image tại chỗ và ảnh hưởng đến scaling/launch template.
- [ECS — Use a custom image to replicate ECS across regions](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-snapshot-and-image-features-to-migrate-instance-data) — sao chép image sang Region mới và tạo ECS.

**Ghi chú triển khai:** Các tên ECS, Region, Image ID, phiên bản ứng dụng, bảng capacity và lệnh trong bài là ví dụ. Tính năng Image Builder/OOS, Instance Refresh, loại image/disk được hỗ trợ, quota và phí có thể khác nhau theo Region/edition. Trước khi triển khai thật, đối chiếu tài liệu Alibaba Cloud hiện hành và thử trong tài khoản được phép; **hoàn thành việc tạo image chưa đủ để khẳng định việc triển khai lại ứng dụng sẽ an toàn**.
