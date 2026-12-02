# Kiến trúc ECS và vòng đời một instance trên Alibaba Cloud

**Elastic Compute Service (ECS)** cung cấp máy chủ ảo có CPU, bộ nhớ, hệ điều hành, đĩa và giao diện mạng để triển khai ứng dụng trên Alibaba Cloud. Một ECS instance có thể chạy API Spring Boot, máy chủ web, tác vụ nền, công cụ vận hành hoặc phần mềm cần quyền kiểm soát hệ điều hành. Tuy nhiên, tạo được một máy ảo mới chỉ là bước đầu: người vận hành còn phải hiểu nó được ghép từ tài nguyên nào, thay đổi trạng thái ra sao, điều gì xảy ra với dữ liệu khi dừng/xóa và khi nào vẫn phát sinh chi phí.

Bài học nằm trong chương **Máy chủ ảo ECS** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Các kiến thức về instance, RAM, VPC, EIP, OSS, RDS, container, serverless, giám sát và chi phí liên kết với nhau trong kiến trúc ứng dụng an toàn, có khả năng mở rộng. Bài tập sử dụng tình huống dịch vụ **orders-api** tại region Singapore.

> **Phạm vi:** bài học mô tả ECS và các hành vi vòng đời được tài liệu Alibaba Cloud công bố đến tháng 11/2026. Tên nút giao diện, tính năng, instance family, khả năng cung ứng và cơ chế thanh toán phụ thuộc region, billing method, image, instance type và cấu hình thực tế. Các ID, CIDR, tên ứng dụng trong ví dụ là dữ liệu giả định để học.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chỉ ra bốn thành phần cốt lõi của ECS instance: **instance type, image, storage và network**.
2. Giải thích quan hệ giữa **region/zone, VPC, vSwitch, ENI, security group, system disk, data disk, image** và **instance ID**.
3. Phân biệt **trạng thái vòng đời** của ECS với **tình trạng hệ điều hành** và **readiness của ứng dụng**.
4. Trình bày chuỗi **Create → Start → Run → Stop/Restart → Start → Release**, cùng tác động lên kết nối, IP, dữ liệu và phí.
5. Phân biệt **Stop Standard Mode**, **Stop Economical Mode**, **Release** và các mô hình **Subscription, Pay-as-you-go, Spot**.
6. Thiết kế cấu hình khởi tạo an toàn, quan sát instance và phương án sao lưu, nhân bản hoặc thay thế khi xảy ra lỗi.

## 2. Kiến trúc một ECS instance

Alibaba Cloud mô tả cấu hình cơ bản của ECS instance gồm **bốn thành phần**:

| Thành phần | Bản chất | Ví dụ cho orders-api | Điều cần quyết định |
| --- | --- | --- | --- |
| **Instance type** | Cấu hình tài nguyên tính toán và hiệu năng | 2 vCPU, 4 GiB RAM, instance family phù hợp | CPU/memory, network bandwidth, PPS, disk IOPS, kiến trúc CPU, giới hạn region/zone |
| **Image** | Hệ điều hành cùng dữ liệu khởi tạo | Ubuntu LTS hoặc Alibaba Cloud Linux | Hệ điều hành, kiến trúc CPU, bản vá, agent, image license, nguồn tin cậy |
| **Storage** | Đĩa hệ thống và tùy chọn dữ liệu | 40 GiB system disk; data disk nếu cần | Dung lượng, ESSD/cloud disk hoặc local disk, IOPS/throughput, backup, encryption |
| **Network** | Kết nối IP và tuyến đi/về qua VPC | VPC 10.40.0.0/16, vSwitch 10.40.1.0/24 | Region/zone, private IP, ENI, security group, EIP/public access, route |

Những cấu hình mở rộng như **instance RAM role**, tags, resource group, key pair, cloud-init/user data, metadata access mode và giám sát không thay thế bốn thành phần cơ bản nhưng ảnh hưởng trực tiếp đến khả năng vận hành.

~~~mermaid
flowchart TB
    CP["Console / OpenAPI / Terraform (control plane)"]
    CP --> ECS["ECS instance: orders-api-01"]
    subgraph Location["Alibaba Cloud: Region ap-southeast-1"]
        subgraph AZ["Availability Zone đã chọn"]
            subgraph VPC["VPC: 10.40.0.0/16"]
                SW["vSwitch: 10.40.1.0/24"]
                ENI["Primary ENI + private IP"]
                SG["Security Group"]
                SW --- ENI
                SG -.-> ENI
                ENI --- ECS
            end
            IMG["Image: Linux/Windows"] --> SYS["System Disk"]
            SYS --> ECS
            DATA["Data Disk (nếu có)"] --> ECS
        end
        ROLE["Instance RAM Role + STS"]
        ROLE -. "Quyền gọi API" .-> ECS
    end
    USER["Client / ALB"] -->|"Đường mạng hợp lệ"| ENI
    ECS -->|"Private connection"| RDS["RDS / OSS internal endpoint"]
~~~

Sơ đồ minh họa **quan hệ logic**: Alibaba Cloud quản lý phần hạ tầng nền; người dùng quản trị hệ điều hành, tài khoản trong máy, phần mềm, dữ liệu và cấu hình bảo mật của ứng dụng theo mô hình trách nhiệm chia sẻ.

### 2.1 Compute: instance family và instance type

**Instance family** nhóm các kiểu cấu hình theo mục tiêu hiệu năng, ví dụ general-purpose, compute-optimized, memory-optimized, GPU, burstable hoặc một số dòng có local storage. **Instance type** là cấu hình cụ thể bên trong family.

Không chọn type chỉ dựa trên vCPU/RAM:

- **CPU:** kiến trúc x86/Arm, mức hiệu năng, khả năng chạy binary và image/container.
- **Memory:** nhu cầu JVM heap, native memory, cache, database connection pool và OS.
- **Network:** băng thông baseline/burst, packet forwarding rate (PPS), số ENI, giới hạn kết nối.
- **Block storage:** số disk hỗ trợ, IOPS/throughput và giới hạn gắn theo instance type.
- **Availability:** không phải type nào cũng có thể mua tại mọi zone; việc yêu cầu type đã hết hàng có thể làm tạo/start thất bại.
- **Billing:** cùng lượng vCPU/RAM nhưng instance family và phương thức thanh toán khác nhau có chi phí khác nhau.

Ví dụ Spring Boot dùng 2 vCPU/4 GiB để học là **giả định khởi đầu**, cần kiểm thử bằng CPU usage, heap, p95 latency, traffic và khả năng mở rộng trước production.

### 2.2 Image: khuôn mẫu cho ổ đĩa hệ thống

**Image** chứa hệ điều hành và dữ liệu phục vụ khởi tạo. Các nhóm image thường gặp:

- **Public image:** Linux/Windows do Alibaba Cloud cung cấp; nên dùng phiên bản được hỗ trợ và cập nhật bảo mật.
- **Custom image:** tự tạo từ một ECS hoặc import để nhất quán cấu hình; cần kiểm soát secrets và tài khoản còn sót trong image.
- **Shared image:** image được tài khoản khác chia sẻ, phải xác minh nguồn.
- **Marketplace image:** image có phần mềm đóng gói sẵn; kiểm tra giấy phép và chi phí.

Khi instance được tạo, image được triển khai lên **system disk** để boot. Image không phải một chương trình tự động đồng bộ mọi thay đổi sau này: khi OS cập nhật hoặc ứng dụng được triển khai lại, phải có chiến lược quản lý phiên bản image và cấu hình.

### 2.3 Storage: system disk, data disk và local disk

| Loại | Chức năng | Vòng đời / rủi ro |
| --- | --- | --- |
| **System disk (cloud disk)** | OS, cấu hình boot và thường cả dữ liệu mặc định trên phân vùng hệ điều hành | Gắn với instance; chính sách giữ/xóa khi release cần xác minh |
| **Data disk (cloud disk)** | Database files, dữ liệu tác vụ, thư mục ứng dụng có nhu cầu lưu riêng | Có thể gắn/tháo ở các điều kiện hỗ trợ; thuộc tính **Release Disk with Instance** quyết định giữ hay xóa khi release |
| **Local disk** | Lưu trữ vật lý gần host, hiệu năng/độ trễ cao cho một số instance family | Phụ thuộc máy chủ vật lý; **không coi là nơi lưu dữ liệu duy nhất**, không dùng snapshot cloud disk trực tiếp cho local disk |
| **Snapshot** | Bản sao dữ liệu cloud disk tại một thời điểm | Phục vụ backup/rollback, thường có phí lưu trữ và chính sách giữ riêng |
| **Custom image** | Khuôn mẫu tái tạo instance | Phục vụ chuẩn hóa cấu hình, không thay thế backup transaction/application |

**Cloud disk dùng cơ chế lưu trữ phân tán có nhiều bản sao** để giảm rủi ro lỗi phần cứng. Cơ chế này **không thay thế backup** khi người dùng xóa nhầm file, ransomware, phần mềm ghi sai dữ liệu hoặc release nhầm disk. ECS **không tự bật backup cho mọi cloud disk**: phải thiết lập snapshot policy hoặc giải pháp backup phù hợp.

### 2.4 Network: VPC, vSwitch, ENI và security group

Mỗi ECS instance trong VPC có **primary elastic network interface (ENI)** với private IP. VPC là ranh giới mạng logic trong **region**; vSwitch thuộc **một availability zone**. Instance được đặt vào vSwitch để có kết nối nội bộ, và security group kiểm soát lưu lượng ingress/egress.

- **Private IP:** dùng giao tiếp ECS ↔ RDS, OSS internal endpoint, ALB nội bộ và các tài nguyên trong mạng có route. Vẫn cần mở đúng security group/ACL.
- **System-assigned public IP:** có thể được cấp khi bật public bandwidth. Địa chỉ này có thể thay đổi sau stop Economical Mode.
- **Elastic IP Address (EIP):** địa chỉ public là tài nguyên riêng có thể gắn với ECS trong trường hợp hỗ trợ; thường được giữ độc lập khi ECS dừng/xóa và có dòng chi phí riêng.
- **Secondary ENI/private IP:** chỉ dùng khi instance type và trường hợp sử dụng hỗ trợ; không mặc định gắn nhiều ENI để giải quyết mọi yêu cầu HA.
- **Security group:** một firewall logic điều khiển cổng/giao thức/địa chỉ nguồn đích. Có public IP **không đồng nghĩa** SSH/HTTP được phép từ Internet.

**Region và zone không phải thuộc tính trang trí.** ECS thuộc một zone tại thời điểm tạo; RDS, vSwitch, cloud disk hoặc ENI có thể có ràng buộc zone. Mô hình nhiều zone giúp giảm một số miền lỗi nhưng cần triển khai nhiều instance/đường vào và xử lý dữ liệu phù hợp.

### 2.5 Danh tính vận hành và danh tính ứng dụng

Phân biệt **hai lớp truy cập**:

1. **Người vận hành gọi ECS OpenAPI/console:** được RAM kiểm soát bởi user/role và action như DescribeInstances, StartInstance, StopInstance, DeleteInstance.
2. **Ứng dụng chạy *bên trong* ECS gọi OSS/RDS hoặc OpenAPI khác:** nên dùng **instance RAM role + STS temporary credentials**; không hardcode AccessKey dài hạn vào image, file cấu hình hoặc script khởi tạo.

Một ECS instance chỉ được gắn **một instance RAM role** cùng lúc; role đó có thể được gắn các permission policy tối thiểu cho nhu cầu ứng dụng. Khi dùng instance metadata service, ưu tiên **Security Hardening Mode** yêu cầu token (IMDSv2) và bảo đảm SDK/cloud-init hỗ trợ; cấu hình này giúp giảm rủi ro đọc metadata trái phép qua SSRF.

## 3. ECS khác container, serverless và Managed Database thế nào?

| Dịch vụ | Bên vận hành phải quản lý | Trường hợp nên dùng |
| --- | --- | --- |
| **ECS** | OS, runtime, patch, ứng dụng, phần lớn agent và dữ liệu trong guest | Ứng dụng cần SSH/admin, software đặc thù, cấu hình tùy biến |
| **ACK (Kubernetes)** | Cluster/workload, container, cấu hình node theo chế độ cụ thể | Nhiều ứng dụng container cần scheduling và rollout có hệ thống |
| **Function Compute** | Code/function, event bindings và cấu hình tài nguyên | Xử lý sự kiện, chạy ngắn hoặc theo nhu cầu mà không quản trị VM trực tiếp |
| **ApsaraDB RDS/PolarDB** | Schema, dữ liệu, truy vấn và các chính sách được người dùng quản lý | Database cần dịch vụ vận hành engine/backup/HA ở mức managed theo gói |

**ECS là một máy chủ có trạng thái riêng**. Đưa nhiều ECS cùng image sau ALB và Auto Scaling có thể tăng tính sẵn sàng, nhưng một ECS duy nhất có trạng thái Running không tạo nên kiến trúc HA. Nếu lưu session hoặc dữ liệu trong RAM/local disk của một máy, việc thay instance có thể làm mất trạng thái đó.

## 4. Quy hoạch trước khi tạo instance

Thiết kế một instance điển hình cần chốt các thông số theo bảng:

| Quyết định | Ví dụ lab | Kiểm tra trước khi tạo |
| --- | --- | --- |
| Account và region | Account lab; **ap-southeast-1** (Singapore) | Quyền RAM, quota, pricing và vùng dữ liệu |
| Availability zone | Một zone có instance type hợp lệ | vSwitch, instance inventory, disk/ENI constraints |
| Image | Ubuntu LTS public image | Kiến trúc CPU, cập nhật bảo mật, image availability |
| Instance type | 2 vCPU/4 GiB (giả định) | Dung lượng JVM, network/IOPS, giá theo giờ |
| Network | VPC **10.40.0.0/16**, vSwitch **10.40.1.0/24** | Không trùng CIDR, route và quyền security group |
| Security group | SSH chỉ từ IP quản trị; 8080 chỉ từ ALB/nguồn lab | Không mở 0.0.0.0/0 cho SSH/RDP nếu không cần |
| Disk | System disk cloud disk, tùy chọn data disk | Dung lượng, mã hóa, mount và chính sách release |
| Access | SSH key hoặc Session Manager | Bảo vệ private key, không lưu password trong repository |
| RAM role | **OrdersOssReadOnlyRole** | Chỉ cấp quyền đọc bucket/prefix thật sự cần |
| Metadata | Token-required nếu tương thích | SDK/agent hỗ trợ IMDSv2 |
| Tags | **environment=lab**, **project=orders**, **owner_team=platform** | Chuẩn tag để lọc cost và inventory |
| Billing | Pay-as-you-go cho lab ngắn | Quota, hạn mức chi phí, lịch stop/release |

Tài nguyên ECS tạo ra có **InstanceId** do hệ thống cấp, thường bắt đầu bằng **i-**. **InstanceName** do người dùng đặt chỉ giúp nhận biết. Khi gọi API quản trị, dùng đúng InstanceId và RegionId; không đoán ID từ tên máy.

## 5. Vòng đời instance: trạng thái nào có ý nghĩa gì?

Theo tài liệu ECS cập nhật ngày **29/10/2026**, trạng thái **API-based** và **console-based** có thể không ánh xạ một-một. Một số cảnh báo hết hạn/khóa hiển thị thành trạng thái riêng trong console nhưng API vẫn trả **Running** hoặc **Stopped**.

### 5.1 Trạng thái thường thấy

| Console state | API state | Chuyển tiếp hay ổn định? | Ý nghĩa vận hành |
| --- | --- | --- | --- |
| **Pending** | Pending | Chuyển tiếp | Instance đã được tạo ở control plane nhưng chưa sẵn sàng chạy |
| **Starting** | Starting | Chuyển tiếp | Đang khởi tạo hoặc bật lại instance |
| **Running** | Running | Ổn định | Compute đã hoạt động; **OS/app vẫn cần kiểm tra health** |
| **Stopping** | Stopping | Chuyển tiếp | Đang shutdown hoặc đưa instance sang trạng thái dừng |
| **Stopped** | Stopped | Ổn định | Instance ngừng phục vụ; có thể bật lại nếu đủ điều kiện |
| **Expiring** | Running | Ổn định kèm cảnh báo | Subscription sắp hết hạn nhưng vẫn đang chạy |
| **Expired** | Stopped | Ổn định kèm cảnh báo | Subscription hết hạn hoặc pay-as-you-go bị dừng do quá hạn thanh toán |
| **Locked** | Stopped | Ổn định kèm cảnh báo | Bị khóa theo chính sách/an ninh, cần quy trình mở khóa |
| **To Be Released** | Stopped | Ổn định kèm cảnh báo | Instance subscription đã được yêu cầu hoàn tiền/chờ giải phóng |

**Released/Deleted** là tình trạng tài nguyên đã bị xóa khỏi danh sách có thể quản lý, **không phải một instance Running/Stopped còn tồn tại để StartInstance**. Có thể còn các bản ghi lịch sử/sự kiện phục vụ kiểm toán; không coi đó là khả năng phục hồi instance đã release.

### 5.2 Sơ đồ vòng đời cơ bản

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Create / RunInstances
    Pending --> Starting: Startup
    Starting --> Running: Boot completed at ECS layer
    Running --> Stopping: StopInstance
    Stopping --> Stopped: Stop completed
    Stopped --> Starting: StartInstance
    Running --> Stopping: RebootInstance
    Stopping --> Starting: Reboot continues
    Running --> Released: Release / Delete
    Stopped --> Released: Release / Delete
    Released --> [*]
~~~

Sơ đồ **lược giản** cho học tập. Các hoạt động **reboot** được tài liệu mô tả qua **Stopping → Starting → Running**, nhưng chi tiết chuyển trạng thái/điều kiện release còn tùy API và billing method. Tài nguyên đã release không thể phục hồi như một instance cũ.

### 5.3 Running khác Healthy khác Ready

~~~text
ECS Lifecycle Status = Running
    |
    v
Instance Health Status = OK?   <-- OS, host, network/storage indicators
    |
    v
Ứng dụng có readiness = 200?  <-- Java runtime, DB, dependencies
    |
    v
ALB health check = healthy?    <-- Backend đang nhận được traffic đúng cách
    |
    v
Synthetic transaction OK?      <-- Người dùng thật làm được việc
~~~

Không lấy **Running** làm dấu hiệu duy nhất để đưa instance vào cân bằng tải. API có thể trả Running ngay khi cloud VM đã khởi động, trong khi cloud-init còn cài package, Java process chưa chạy hoặc database chưa kết nối được.

ECS có **health status** tách biệt với lifecycle: ví dụ **Initializing**, **Impaired**, **OK**, **InsufficientData**. Một instance Running với health **Impaired** có thể gặp lỗi ở OS, host, storage hoặc network. Ứng dụng cũng có thể trả HTTP 500 dù instance health **OK**, nên phải giám sát cả các lớp.

## 6. Tạo instance và chuỗi khởi tạo

### 6.1 Quy trình từ console hoặc OpenAPI

1. Chọn **region, zone**, VPC/vSwitch và xác minh inventory/quota instance type.
2. Chọn **billing method** và instance type thích hợp.
3. Chọn image, dung lượng/loại **system disk** và data disk nếu cần.
4. Gán security group, network mode, EIP/public bandwidth nếu thực sự cần, SSH key và RAM role.
5. Gắn tags, chọn metadata security mode, cấu hình user data/cloud-init và kiểm tra dự toán.
6. Tạo instance; hệ thống cấp InstanceId và provisioning các tài nguyên liên quan.
7. Theo dõi **Pending → Starting → Running** và sau đó kiểm tra **instance health + ứng dụng**, không chỉ status.
8. Truy cập qua **Session Manager/SSH/RDP** theo OS và chính sách mạng; cập nhật hệ điều hành, xác minh log khởi tạo.

**RunInstances** (API tạo hàng loạt) thường tạo và **tự khởi động** instance; **CreateInstance** có thể tạo instance ban đầu ở trạng thái **Stopped** và cần lệnh StartInstance tùy API/workflow. Tạo qua console thông thường cũng tự khởi động. Các thao tác tạo là **bất đồng bộ**: nhận được InstanceId trong API response chưa có nghĩa VM đã Running; phải poll trạng thái với khoảng chờ hợp lý, đặt timeout và xử lý sự kiện tạo thất bại.

### 6.2 Quá trình boot bên trong VM

~~~mermaid
flowchart LR
    A["API chấp nhận yêu cầu"] --> B["Cấp instance type, disk, ENI"]
    B --> C["Image trên system disk"]
    C --> D["Firmware / kernel / OS boot"]
    D --> E["cloud-init / user data"]
    E --> F["systemd / service startup"]
    F --> G["Readiness, ALB health OK"]
~~~

Các lớp này có thể hoàn tất ở những thời điểm khác nhau. Đối với automation, kiểm tra **API lifecycle state**, sau đó dùng **health check riêng** hoặc công cụ quản lý cấu hình để xác nhận ứng dụng đã sẵn sàng.

### 6.3 Ví dụ cloud-init dành cho lab Ubuntu

Đoạn sau là **ví dụ cấu hình user data** dùng cú pháp cloud-init. Image phải hỗ trợ cloud-init và có package manager apt; khi thực tế còn phải cân nhắc repository và chính sách egress. Không nhúng credentials.

~~~yaml
#cloud-config
package_update: true
packages:
  - nginx
runcmd:
  - [ systemctl, enable, --now, nginx ]
final_message: "nginx installation requested by cloud-init"
~~~

Sau khi instance Running, kiểm tra qua console/SSH vào lab:

~~~bash
sudo systemctl status nginx --no-pager
curl -I http://127.0.0.1/
sudo cloud-init status --long
~~~

Nếu Nginx đã chạy nội bộ nhưng client ngoài không truy cập, kiểm tra security group, VPC route, public ingress và firewall hệ điều hành; không cần tắt firewall để xử lý nhanh. Với ứng dụng Spring Boot, thay Nginx bằng quy trình cài Java, đẩy artifact, tạo service systemd và kiểm tra **/actuator/health/readiness** theo cơ chế cấu hình ứng dụng.

## 7. Các thao tác vòng đời thường gặp

| Thao tác | Trạng thái trước phù hợp | Chuyển trạng thái kỳ vọng | Tác động cần lưu ý |
| --- | --- | --- | --- |
| **CreateInstance / RunInstances** | Chưa có instance | Pending → Starting → Running, hoặc Pending/Stopped tùy API | Tạo VM, disk, ENI, tính phí theo billing method |
| **StartInstance** | Stopped, hoặc trạng thái cho phép tái kích hoạt | Starting → Running | Bắt đầu chạy OS/app, có thể đổi system-assigned public IP sau Economical Mode |
| **StopInstance** | Running | Stopping → Stopped | Ngắt dịch vụ; Standard/Economical khác nhau về giữ tài nguyên và phí |
| **RebootInstance** | Running | Stopping → Starting → Running | Dừng rồi khởi động lại OS; có thể gián đoạn kết nối |
| **Thay instance type** | Tùy điều kiện type/billing; thường cần dừng | Stopped → thao tác cấu hình → Starting | Cần kiểm tra tính tương thích, stock và phí mới |
| **Reset password / Reinitialize disk** | Tùy tác vụ | Có thể cần restart/stop | Cần hiểu tác động tới user, OS và dữ liệu; reinitialize có thể xóa dữ liệu OS |
| **Release / DeleteInstance** | Theo điều kiện billing và bảo vệ release | Tài nguyên không còn tồn tại | Không thể khôi phục instance cũ; disk/EIP có thể giữ hoặc xóa theo thuộc tính |

### 7.1 Restart ở control plane khác reboot trong guest OS

- **RebootInstance** qua ECS console/API là thao tác quản lý instance; phù hợp khi cần áp dụng thay đổi hạ tầng/cấu hình yêu cầu restart ở lớp ECS.
- **sudo reboot** trong Linux chỉ khởi động lại OS; một số thay đổi như instance type hoặc cấu hình liên quan ở lớp ECS có thể cần dùng **ECS console/API restart**.
- **Force reboot/force stop** tương đương mất điện đối với guest: dữ liệu chưa flush vào disk có thể bị mất và filesystem/database có nguy cơ hỏng.

Trước restart production, đặt ALB backend ở trạng thái drain/quiesce nếu có, hoàn tất request đang chạy, backup khi cần và kiểm tra khả năng tự khởi động dịch vụ sau reboot. Trong nhóm nhiều instance, cập nhật tuần tự để giữ năng lực phục vụ.

### 7.2 Stop Standard Mode

Ở **Standard Mode**, compute resources và network resources được **giữ lại** khi dừng. Instance thường start lại nhanh hơn và không bị rủi ro xin lại vCPU/RAM do release tài nguyên ở Economical Mode.

**Phí vẫn có thể tiếp tục**:

- Subscription: phí subscription đã thanh toán không được hoàn chỉ vì Stop.
- Pay-as-you-go Standard Mode: phí compute/type và các tài nguyên gắn vẫn tiếp tục cho đến khi release hoặc đổi phương án hợp lệ.
- Cloud disk, EIP, snapshot và các dịch vụ liên quan vẫn có thể thu phí theo cấu hình riêng.

Standard Mode phù hợp hơn khi cần **bật lại nhanh**, giữ tài nguyên đã có và duy trì kế hoạch công suất trong lab/production.

### 7.3 Stop Economical Mode

**Economical Mode** (trước đây gọi là *No Fees for Stopped Instances*) được hỗ trợ cho **pay-as-you-go/spot instance đáp ứng điều kiện**, trong **VPC**, không có local disk hoặc persistent memory thuộc nhóm không hỗ trợ. Phải chọn chế độ này qua **ECS console/API**; chạy lệnh shutdown từ bên trong Linux/Windows **không tự kích hoạt Economical Mode**.

| Thành phần | Khi stop Economical Mode | Tác động |
| --- | --- | --- |
| vCPU, memory và tài nguyên tính toán tương ứng | Được giải phóng | Dừng phí compute theo phạm vi hỗ trợ |
| System-assigned public IP | Được giải phóng | Khi start lại có thể được cấp IP khác |
| Private IP của ENI | Được giữ | Cấu hình private network tiếp tục gắn với instance |
| System disk và cloud data disks | Được giữ | Dữ liệu còn, **phí disk tiếp tục** |
| EIP đã gắn | Tồn tại độc lập | IP EIP có thể giữ, **phí EIP vẫn áp dụng** |
| Snapshots | Được giữ theo lifecycle riêng | Vẫn có phí snapshot theo chính sách |
| Compute capacity lúc Start | Phải xin lại | Có thể **không start được vì hết stock**, nhất là region/zone đông tải |

Với workload production cần luôn sẵn sàng, **không coi Economical Mode là cách miễn phí giữ nóng một máy dự phòng**. Khi instance đã giải phóng tài nguyên tính toán, việc start lại không có bảo đảm luôn đủ inventory. Dùng Economical Mode cho lab, dev/test hoặc các tác vụ có thể chờ; nếu dùng cho workload quan trọng phải có kế hoạch thay thế.

Ví dụ thao tác API (mã minh họa, **không chạy vào tài khoản thật khi chưa chọn instance lab**):

~~~text
API: StopInstance
RegionId    = ap-southeast-1
InstanceId  = <instance-id-lab>
StoppedMode = StopCharging   # Economical Mode, nếu đủ điều kiện
ForceStop   = false          # Graceful stop

API: StartInstance
RegionId   = ap-southeast-1
InstanceId = <instance-id-lab>
~~~

Lưu ý: yêu cầu **StopCharging** đối với instance không đủ điều kiện có thể kết thúc bằng **Standard Mode** mà không báo lỗi tương ứng. Sau thao tác phải xác minh **mode thực tế** và dòng billing, không kết luận chỉ từ request đã gửi.

## 8. Mô hình thanh toán liên quan trực tiếp đến vòng đời

| Billing method | Đặc điểm | Stop | Release/expiry |
| --- | --- | --- | --- |
| **Subscription** | Thanh toán trước theo kỳ | Không tự được hoàn tiền khi dừng | Phải gia hạn/hủy theo quy tắc; hết hạn có thời hạn giữ tài nguyên và ngày release theo chính sách |
| **Pay-as-you-go** | Trả theo usage của tài nguyên | Standard vẫn tính compute; Economical giảm phí compute nếu đủ điều kiện | Release chấm dứt phí compute/type, còn tài nguyên tách rời có thể tiếp tục bị tính |
| **Spot Instance** | Giá biến động, có nguy cơ bị reclaim | Có điều kiện Economical tùy loại; không bảo đảm start thành công | Có thể bị thu hồi theo chính sách spot; tránh lưu dữ liệu không có backup |

**Không có quy tắc “Stopped = không mất tiền”.** Để dự toán đúng, tách phí instance type, system/data disk, snapshot, EIP/public bandwidth, image license, network traffic và các sản phẩm như ALB, NAT, CloudMonitor/SLS nếu có.

### Ví dụ tính chi phí giả định

Giả sử một máy dev **pay-as-you-go** chỉ chạy 8 giờ/ngày, 20 ngày/tháng:

~~~text
Giờ chạy:             8 × 20 = 160 giờ/tháng
Giờ dừng:             24 × 30 - 160 = 560 giờ/tháng
Đơn giá compute giả định = 0,08 USD/giờ
Giá disk giả định       = 10 USD/tháng

Nếu stop Standard Mode:
  Compute: 720 × 0,08 = 57,60 USD
  Disk:                  10,00 USD
  Tổng minh họa:         67,60 USD

Nếu stop Economical Mode đủ điều kiện:
  Compute: 160 × 0,08 = 12,80 USD
  Disk:                  10,00 USD
  Tổng minh họa:         22,80 USD

Chênh lệch giả định:     44,80 USD/tháng
~~~

Đây là **bài tính giả định**, bỏ qua image license, snapshot, network, EIP, số giờ billable thực và thuế/ưu đãi. Giá thật lấy từ **ECS Pricing/Cost Management** tại region đã chọn. Ngoài tiết kiệm phí, hãy tính cả **rủi ro không start lại do thiếu stock**, thời gian boot và thời gian app warm-up.

## 9. Release: phân biệt xóa VM với giữ/xóa dữ liệu

**Release/DeleteInstance là thao tác phá hủy tài nguyên**, khác hoàn toàn Stop. Alibaba Cloud không hỗ trợ khôi phục trực tiếp một instance đã release chỉ bằng InstanceId cũ. Cần chủ động backup và có kế hoạch dựng lại instance.

| Tài nguyên | Khi release ECS | Việc phải xác minh |
| --- | --- | --- |
| **Instance ID và VM compute** | Bị giải phóng | Không thể StartInstance bằng ID cũ |
| **System-assigned public IP** | Bị giải phóng | Không dùng lại địa chỉ này như một cam kết |
| **System disk** | Thường release cùng instance; có chế độ cấu hình giữ lại dưới dạng disk | Kiểm tra thuộc tính **Release Disk with Instance** |
| **Cloud data disk** | Nếu bật **Release Disk with Instance** thì bị xóa; nếu tắt sẽ tách/giữ lại | Kiểm tra từng disk, mount, mã hóa, snapshot và hóa đơn |
| **Local disk** | Dữ liệu không còn an toàn khi instance/host mất | Phải có backup/replication từ trước |
| **EIP** | Thường được tự tách khỏi instance và **giữ lại** | Xem có cần gán lại hoặc chủ động release EIP để tránh phí |
| **Snapshot** | Có lifecycle/retention riêng | Kiểm tra snapshot policy, retention, billing |
| **Custom image** | Có lifecycle riêng, không tự biến mất theo VM gốc | Kiểm tra phí snapshot/image và quyền chia sẻ |
| **Các dịch vụ khác** | ALB, NAT, OSS, RDS không bị xóa chỉ do release ECS | Kiểm kê tài nguyên phụ thuộc theo tags/cost center |

**Release protection** giúp giảm nguy cơ vô tình xóa instance, nhưng không thay thế backup, RAM least privilege hay quy trình phê duyệt. Với production, chỉ release sau khi hoàn thành kế hoạch chuyển tải, lưu backup, kiểm tra tài nguyên liên quan và khả năng rollback bằng hạ tầng mới.

### Stop, Reboot, Reinitialize và Replace khác nhau

- **Stop:** giữ instance tồn tại nhưng tạm không chạy.
- **Reboot:** giữ instance, khởi động lại OS/quy trình.
- **Reinitialize system disk:** cài đặt lại hệ điều hành từ image hoặc thao tác tương đương; dữ liệu trên system disk chịu rủi ro **bị xóa**.
- **Replace instance:** tạo VM mới từ image/template để thay VM lỗi hoặc triển khai phiên bản mới; sẽ có **InstanceId mới**.
- **Release:** hủy bỏ instance cũ; chỉ có thể dựng tài nguyên khác từ image/snapshot/backup nếu đã chuẩn bị.

## 10. Theo dõi và quản lý ECS an toàn

### 10.1 Các lớp quan sát cần có

| Nguồn | Quan sát | Ý nghĩa |
| --- | --- | --- |
| **ECS DescribeInstances / Console** | InstanceId, region/zone, status, type, disk, IP, billing method | Xác định đối tượng đúng và trạng thái |
| **ECS Health Status** | Initializing, OK, Impaired, InsufficientData | Phát hiện vấn đề OS/hạ tầng |
| **CloudMonitor** | CPU%, network in/out, disk IOPS, disk utilization và metrics hỗ trợ | Tìm thiếu tài nguyên và xu hướng lỗi |
| **Cloud Assistant / Session Manager** | Lệnh quản trị và khả năng kết nối theo quyền | Khắc phục sự cố mà không cần mở SSH public khi phù hợp |
| **ActionTrail** | Ai thay instance, security group, disk, EIP hoặc start/stop/release | Kiểm toán control-plane changes |
| **OS logs** | systemd/journal, kernel log, disk mount, cloud-init | Chẩn đoán boot và dịch vụ trong guest |
| **ALB health + app metrics** | Readiness, RPS, p95/p99 latency, error rate | Xác định ứng dụng có phục vụ yêu cầu thật không |
| **Cost Management** | Giá compute, disk, EIP, snapshot theo tags/project | Kiểm soát ngân sách và instance không dùng |

Sử dụng tags nhất quán như **project=orders**, **environment=prod**, **owner_team=platform**, **managed_by=terraform** để lọc inventory và chi phí. Không dùng instance name làm khóa duy nhất của hệ thống CMDB; lưu cả **account, region, InstanceId**.

### 10.2 Các thực hành bảo mật căn bản

1. Chọn image đáng tin cậy, cập nhật OS, runtime và agent theo quy trình thay đổi.
2. Dùng **SSH key/Session Manager** cho vận hành; không để RDP/SSH mở Internet rộng nếu không cần.
3. Giới hạn security group theo nguồn, port và mục đích; ALB frontend được mở công cộng khi ứng dụng cần, nhưng backend ECS chỉ cần mở tới nguồn phù hợp.
4. Gắn **instance RAM role** cấp quyền tối thiểu để ứng dụng gọi OSS/Alibaba API; không đưa AccessKey vào user data, image, AMI-like template hoặc biến môi trường public.
5. Ưu tiên **token-required metadata access**; kiểm tra tương thích SDK/cloud-init trước khi chỉ bật chế độ bảo mật cứng.
6. Mã hóa cloud disk/snapshot khi yêu cầu bảo mật; quản lý KMS key, backup và quyền restore.
7. Bật release protection với máy quan trọng và có chính sách snapshot/backup định kỳ; **thử restore** thay vì chỉ nhìn báo cáo backup thành công.
8. Đặt cảnh báo CPU, RAM (nếu có agent), filesystem gần đầy, disk I/O, health Impaired, network errors và thay đổi trạng thái bất thường.

## 11. Kiến trúc ECS có tính sẵn sàng cao

Một ECS instance **không tự trở thành HA** nhờ cloud provider. Nếu instance hỏng, zone gặp sự cố hoặc phải dừng để nâng cấp, ứng dụng trên một máy sẽ bị gián đoạn. Kiến trúc tối thiểu cho web/API có thể dùng:

~~~mermaid
flowchart TB
    USER["Khách hàng"] --> ALB["Public ALB"]
    subgraph VPC["VPC trong một region"]
      ALB --> A["ECS-A: Zone 1"]
      ALB --> B["ECS-B: Zone 2"]
      A --> DATA["RDS managed HA / data service"]
      B --> DATA
    end
    AS["Auto Scaling + image / launch template"] -.-> A
    AS -.-> B
    MON["CloudMonitor + ALB health"] -.-> ALB
~~~

Các điểm cần kiểm tra:

- **Hai zone:** giảm rủi ro khi một zone lỗi, nhưng vẫn dùng chung một region.
- **ALB:** chỉ route tới backend khỏe; health check ứng dụng phải phản ánh readiness.
- **Auto Scaling:** tạo/thu hồi instance theo template, metric và chính sách; không tự động bảo vệ dữ liệu nếu ứng dụng lưu trên local disk.
- **Externalized state:** session, file upload và dữ liệu nghiệp vụ nên lưu trên RDS/Redis/OSS/NAS hoặc dịch vụ thích hợp theo yêu cầu consistency.
- **Image / launch template:** nên cho phép tái tạo node nhanh bằng cấu hình nhất quán, nhưng cần chiến lược cập nhật OS và phiên bản ứng dụng.
- **Backup/DR:** snapshot hoặc backup và kiểm thử restore cho dữ liệu; nhiều instance không thay thế kế hoạch disaster recovery.

Khi kết hợp container ACK, ECS có thể là node compute của cluster; nhưng quy trình quản lý node cần tuân theo công cụ/quyền của ACK thay vì coi node là VM thủ công không có owner.

## 12. Ví dụ thực hành: dựng và vận hành orders-api lab

**Yêu cầu:** tạo một ECS Ubuntu trong VPC Singapore để chạy ứng dụng thử, kiểm tra vòng đời mà không để lộ credential hoặc vô tình mất dữ liệu.

### 12.1 Lập cấu hình và tiêu chí

~~~yaml
# Bản mô tả thiết kế lab, KHÔNG phải payload API chính thức.
module: CLOUD_PROVIDERS_ALIBABA
region: ap-southeast-1
environment: lab
instance_name: orders-api-lab-01
instance_type: "2 vCPU / 4 GiB (choose an available type)"
image: "Ubuntu LTS official image matching CPU architecture"
network:
  vpc_cidr: 10.40.0.0/16
  vswitch_cidr: 10.40.1.0/24
  security_group:
    inbound:
      - "SSH/22 only from approved admin IP, or use Session Manager"
      - "HTTP/80 only from approved test source or ALB"
storage:
  system_disk: "40 GiB cloud disk; size illustrative"
  data_disk: "optional; snapshot policy if used"
identity:
  ram_role: "least-privilege, only if app needs cloud API"
  instance_metadata_access_mode: "security hardening"
billing: "pay-as-you-go, with cost alert"
tags:
  environment: lab
  project: orders
  managed_by: manual-lab
~~~

**Đây là tài liệu thiết kế**, người học cần chọn instance type, image ID, zone và các tài nguyên có thật trong console. Không có tên type nào được bảo đảm luôn còn hàng ở mọi zone.

### 12.2 Các bước thực hành

1. Tạo/chọn VPC, vSwitch, security group; kiểm tra route public nếu cần truy cập từ ngoài.
2. Tạo ECS pay-as-you-go bằng **Custom Launch**, chọn cấu hình như mô tả; hạn chế public SSH bằng nguồn IP quản trị.
3. Ghi lại **InstanceId**, region, zone, trạng thái **Pending/Starting/Running**, IP private/public, system disk ID và billing method.
4. Chờ **Running**, kiểm tra health **OK** rồi đăng nhập an toàn, xem log cloud-init và chạy thử Nginx hoặc ứng dụng lab.
5. Dùng **graceful Reboot** và xác minh các dịch vụ tự lên; đo thời gian app sẵn sàng sau khi lifecycle quay về Running.
6. Thực hiện **Stop Standard Mode** khi được cho phép; xác minh Stopping → Stopped, disk/private IP giữ nguyên và phí compute vẫn tiếp tục.
7. Nếu instance đủ điều kiện, thử **Stop Economical Mode**; xác minh những thành phần được giải phóng, biến động public IP, sau đó thử Start và kiểm tra ứng dụng.
8. Tạo snapshot/backup, kiểm tra data disk release policy và khả năng phục hồi ở môi trường lab trước khi dọn dẹp.
9. Thực hiện release chỉ trong **môi trường lab được ủy quyền**, kiểm tra tài nguyên tách rời còn phát sinh chi phí như EIP, snapshot, disk.

Không cần bật public IP nếu có Session Manager hoặc đường kết nối nội bộ phù hợp. Nếu phải mở cổng cho demo, giới hạn nguồn và gỡ sau khi hoàn thành.

### 12.3 Dữ liệu quan sát mẫu

| Mốc | Kết quả mong đợi | Bằng chứng |
| --- | --- | --- |
| Tạo instance | InstanceId được cấp | Console/API response |
| Bật instance | Pending/Starting → Running | ECS status/Activity |
| OS sẵn sàng | Health OK | ECS health status |
| App sẵn sàng | HTTP readiness thành công | Curl hoặc ALB health |
| Reboot | Gián đoạn ngắn rồi Running, app tự lên | OS log + synthetic check |
| Stop Standard | Stopped, dữ liệu cloud disk còn | ECS state, disk attachment |
| Stop Economical | Stopped, compute được giải phóng nếu đủ điều kiện | Stop mode, IP/billing status |
| Start lại | Running, ứng dụng khởi tạo lại | Status + readiness |
| Release lab | Instance không còn quản lý được | Console và billing resource inventory |

## 13. Các lỗi điển hình và cách xử lý

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Không thể tạo ECS | Hết stock/quota, image không đúng type/zone, thiếu quyền RAM | Chọn region/zone, kiểm tra tồn kho/type, quota và mã lỗi API |
| API Create/Run trả InstanceId nhưng không thấy Running | Provisioning bất đồng bộ hoặc sự kiện tạo lỗi | Poll DescribeInstances, xem instance history events |
| Status Running nhưng không SSH được | OS chưa boot xong, security group/ACL/route, sai private key | ECS health, VNC/Session Manager, public/private IP và security group |
| Running, SSH được nhưng app 502/503 | Ứng dụng chưa ready, port/listener sai, ALB backend chưa healthy | systemd/journal, app logs, curl localhost, ALB health |
| Instance Health Impaired | OS treo/OOM hoặc host/network/storage suy giảm | Health details, screenshots, OS metrics, support nếu cần |
| Stop xong vẫn bị tính phí | Subscription/Standard Mode, disk/EIP/snapshot còn phí | Xem Stop Mode và billable items trong Cost Management |
| Start sau Economical Mode lỗi NoStock | Compute bị release, zone thiếu instance type | Kiểm tra quota/inventory và phương án type khác |
| Public IP thay đổi sau stop/start | System-assigned IP bị giải phóng trong Economical Mode | Kiểm tra EIP hay public IP tĩnh của instance, cập nhật DNS |
| Dữ liệu trên disk biến mất sau reboot | Data disk chưa mount qua fstab hoặc path app sai | Kiểm tra lsblk, df, /etc/fstab và disk ID; không format khi chưa xác minh |
| Instance reboot xong nhưng type mới chưa có hiệu lực | Dùng reboot trong OS thay vì ECS console/API | Dùng quy trình restart theo tài liệu thao tác cụ thể |
| Release rồi không tìm thấy VM | Tài nguyên đã bị xóa | Dựng mới từ image/snapshot/backup có sẵn; không cố Start ID cũ |
| Hóa đơn vẫn tăng sau release | EIP, disk giữ lại, snapshot, ALB/NAT hoặc dịch vụ khác chưa dọn | Kiểm kê theo resource group/tags và billable item |

**Trình tự chẩn đoán ngắn:** xác định **account/region/InstanceId** → **lifecycle status** → **ECS health status** → **OS boot/cloud-init** → **ENI/route/security group** → **ứng dụng và dependency** → **billing / tài nguyên còn tồn tại**. Nhiều lỗi “instance Running nhưng không dùng được” thuộc phần OS, networking hoặc application; không giải quyết bằng cách xóa máy rồi tạo lại khi chưa có backup.

## 14. Bài tập tự đánh giá

**Tình huống A — vận hành lab:** nhóm đào tạo cần 10 ECS máy học chỉ dùng từ 9:00 đến 18:00, thứ Hai–thứ Sáu. Yêu cầu tiết kiệm chi phí, chấp nhận phải chờ start và không đặt dữ liệu quan trọng trong local disk.

1. Chọn Standard hay Economical Mode khi stop ngoài giờ? Nêu **điều kiện** để Economical Mode hoạt động.
2. Tính số giờ compute theo lịch trong tháng giả định 4 tuần (5 ngày/tuần, 9 giờ/ngày). Những phí nào vẫn phát sinh khi instance đã stop Economical?
3. Mô tả rủi ro khi start 10 instance đồng thời và cách giảm rủi ro không đủ inventory.
4. Thiết kế bộ tag để OOS chọn đúng **lab** thay vì vô tình stop **production**.
5. Giải thích vì sao shutdown từ bên trong Ubuntu không giống StopInstance với StoppedMode=StopCharging.

**Tình huống B — ứng dụng production:** một API Spring Boot trên một ECS duy nhất tại Singapore, có system disk 40 GiB, data disk 100 GiB và một system-assigned public IP. Nhóm muốn tăng instance type, cập nhật OS, không làm mất dữ liệu và sẵn sàng chịu lỗi một zone.

1. Vẽ các thành phần ECS: instance type, image, system/data disk, primary ENI, private/public IP, vSwitch, security group, RAM role.
2. Đề xuất quy trình backup/snapshot và một phép thử restore trước khi thay instance type hoặc hệ điều hành.
3. Giải thích vì sao chỉ Stop rồi Start **không giải quyết** single point of failure.
4. Đề xuất kiến trúc ít nhất **hai ECS khác zone + ALB**, tách session/dữ liệu khỏi máy và dùng kiểm tra ứng dụng.
5. Nếu buộc phải release instance cũ, lập bảng dự đoán điều gì xảy ra với **InstanceId, IP, system disk, data disk, EIP (nếu có)** và snapshot.
6. Nêu cách xác nhận toàn bộ traffic đã chuyển sang cụm mới trước khi release.

### Gợi ý đối chiếu

- Tình huống A có **20 ngày × 9 giờ/ngày = 180 giờ tính toán cho mỗi máy**, nếu mỗi lần start thành công và phần còn lại ở Economical Mode. Disk/EIP/snapshot vẫn có chi phí tùy tài nguyên.
- Trong Economical Mode, không bảo đảm tài nguyên compute còn sẵn để start; system-assigned public IP có thể thay đổi.
- Tình huống B cần đánh giá **dữ liệu/OS, ứng dụng, route/network và tài nguyên ràng buộc** như một thể thống nhất. Snapshot chỉ bảo vệ cloud disk tại điểm thời gian, không tự động biến một VM thành multi-zone HA.
- Với một ECS duy nhất, lifecycle **Running** không đảm bảo application health **OK**. Production cần health check ở cấp ứng dụng và phương án chịu lỗi của tầng dữ liệu.

## 15. Tài liệu Alibaba Cloud chính thức

Các liên kết dưới đây được đối chiếu theo nội dung công bố đến **11/2026**. Khi thực hành hãy dùng tài liệu đúng region, billing method và phiên bản API:

- [ECS — Instance overview and lifecycle](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52) — bốn thành phần cấu hình, trạng thái API/console và chuyển tiếp vòng đời.
- [ECS — Create an instance by using the wizard](https://www.alibabacloud.com/help/en/ecs/user-guide/create-an-instance-by-using-the-wizard) — thứ tự lựa chọn image/type/VPC/SG/disk.
- [ECS API — RunInstances](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-runinstances) — tạo VM bất đồng bộ và theo dõi trạng thái.
- [ECS — Start an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/start-an-instance) — điều kiện bật và trạng thái Starting → Running.
- [ECS — Stop an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance) — graceful/force stop, Standard và Economical Mode.
- [ECS — Restart an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances) — restart ECS so với reboot trong OS, xử lý ứng dụng.
- [ECS — Economical mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode) — điều kiện, lợi ích, tài nguyên giữ lại và rủi ro NoStock.
- [ECS — Release an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance) — mất dữ liệu và giữ lại EIP/cloud disks theo thuộc tính.
- [ECS — View instance health status](https://www.alibabacloud.com/help/en/ecs/user-guide/view-the-health-status-of-an-instance) — phân biệt Running và OK/Impaired.
- [ECS — Instance RAM roles](https://www.alibabacloud.com/help/en/ecs/user-guide/attach-an-instance-ram-role-to-an-ecs-instance) và [Instance metadata security hardening](https://www.alibabacloud.com/help/en/ecs/user-guide/access-instance-metadata-using-hardened-only-mode) — credentials tạm thời và IMDS token.
- [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview) và [Backup and restore ECS data](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions) — chính sách backup/restore.
- [ECS — Local disks](https://www.alibabacloud.com/help/en/ecs/user-guide/local-disks) — đặc điểm và rủi ro lưu trữ tại host.
