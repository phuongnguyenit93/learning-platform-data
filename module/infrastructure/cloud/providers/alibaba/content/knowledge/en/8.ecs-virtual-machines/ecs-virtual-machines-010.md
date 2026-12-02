# Thay đổi cấu hình, dừng máy và ảnh hưởng đến ứng dụng trên Alibaba Cloud ECS

## 1. Bối cảnh và mục tiêu

Trong vận hành **Elastic Compute Service (ECS)** của Alibaba Cloud, một lệnh tưởng đơn giản như **Stop**, **Restart** hoặc **Change Instance Type** có thể làm API ngừng nhận request, mất phiên đăng nhập, gián đoạn kết nối cơ sở dữ liệu hoặc thay đổi địa chỉ public. Ngược lại, giữ ECS không sử dụng ở trạng thái Running có thể làm tăng chi phí không cần thiết. Vì vậy quản lý cấu hình ECS phải kết hợp giữa hiểu trạng thái tài nguyên, khả năng phục vụ ứng dụng, bảo toàn dữ liệu và cơ chế tính phí.

Bài học thuộc chương **Máy chủ ảo ECS** của mô-đun **CLOUD_PROVIDERS_ALIBABA**, trong lộ trình xây dựng và vận hành ứng dụng trên Alibaba Cloud từ quyền truy cập, VPC, ECS, OSS, RDS đến container, serverless và tích hợp sự kiện. Trọng tâm ở đây là **thay đổi cấu hình, dừng máy và ảnh hưởng đến ứng dụng**, bao gồm lựa chọn phương án thay đổi an toàn, chuẩn bị trước, kiểm tra sau và khôi phục khi gặp lỗi.

Sau khi học, bạn có thể:

1. Phân biệt trạng thái **Running, Stopping, Stopped, Starting** với **sức khỏe ứng dụng**.
2. Phân biệt **Restart**, **Stop/Start**, **Force Stop**, **Release** và thay thế instance bằng máy mới.
3. Giải thích tác động của việc đổi instance type (vCPU/RAM), băng thông, cloud disk và image/OS.
4. Chọn **Standard Mode** hoặc **Economical Mode** có cân nhắc khả năng khởi động lại, địa chỉ IP và hóa đơn.
5. Lập kế hoạch thay đổi ECS có yêu cầu backup, kiểm tra quota, drain traffic, rollback và kiểm chứng.
6. Phân tích tác động tới Spring Boot API, RDS, OSS, ALB, Auto Scaling và những workload stateful.
7. Thực hiện lab thay cấu hình và stop/start trong sandbox, ghi nhận metric, trạng thái và chi phí.

## 2. Nhận diện đúng tài nguyên ECS và các lớp trạng thái

Một ECS instance là sự kết hợp của instance type (vCPU, RAM và năng lực I/O), image/OS, system disk, có thể có data disk, cấu hình mạng vSwitch/ENI/Security Group, private/public IP, metadata, role và phương thức thanh toán.

Không nên xem một ECS là toàn bộ ứng dụng. Dịch vụ có thể còn phụ thuộc vào RDS, Redis, OSS, DNS, ALB và các dịch vụ mạng. Trạng thái **Running** chỉ cho thấy instance đã chạy ở lớp hạ tầng; ứng dụng vẫn có thể lỗi khi JVM chưa khởi động, database không reachable, certificate hết hạn hoặc readiness check không đạt.

| Lớp | Trạng thái/tín hiệu | Câu hỏi cần trả lời |
|---|---|---|
| Điều khiển ECS | Running, Stopping, Stopped, Starting | Instance hiện có nhận lệnh quản trị được không? |
| Hệ điều hành | boot, kernel, filesystem, network agent | Máy đã khởi động và nhận đủ thiết bị chưa? |
| Ứng dụng | process, systemd, HTTP health, readiness | Service đã chấp nhận request chưa? |
| Dữ liệu | filesystem mount, DB kết nối, transaction | Dữ liệu và phụ thuộc có sẵn không? |
| Mạng | private IP, EIP, Security Group, route, DNS | Người dùng và các service khác có truy cập đúng máy không? |
| Khả dụng | ALB backend healthy, tỷ lệ 5xx, latency | Khách hàng thực tế có hoàn thành giao dịch không? |
| Chi phí | instance type, disk, EIP, snapshot, data transfer | Khi thay trạng thái, thành phần nào vẫn bị tính phí? |

### 2.1. Vòng đời đơn giản hóa

~~~mermaid
stateDiagram-v2
    [*] --> Pending: Tạo ECS
    Pending --> Starting
    Starting --> Running: Boot thành công
    Running --> Stopping: Stop
    Stopping --> Stopped: Tắt xong
    Stopped --> Starting: Start
    Running --> Running: Restart / thay đổi chạy lại
    Stopped --> [*]: Release
    Running --> [*]: Release theo điều kiện API
~~~

Sơ đồ mang tính khái quát để học vòng đời; ECS có thêm trạng thái/điều kiện API và quy trình release riêng. **Restart không phải chuyển trạng thái không gián đoạn**: node vẫn ngừng nhận request trong thời gian hệ điều hành được reboot. Một lệnh API hoàn tất việc nhận yêu cầu cũng chưa bảo đảm máy đã Running hoặc HTTP health đã thành công.

### 2.2. So sánh các thao tác dễ nhầm

| Thao tác | ECS còn tồn tại? | Ứng dụng có gián đoạn? | Dữ liệu cloud disk thông thường | Điểm cần lưu ý |
|---|---|---|---|---|
| Restart bình thường | Có | Có | Giữ nguyên, nhưng phải shutdown/flush an toàn | Dùng khi cần reboot OS hoặc áp dụng thay đổi |
| Force Restart | Có | Có, có thể đột ngột | Có nguy cơ mất dữ liệu chưa ghi và lỗi filesystem | Chỉ dùng khi bình thường không đáp ứng |
| Stop Standard | Có | Có cho đến khi Start | Cloud disk được giữ | Compute vẫn bị tính phí theo chế độ áp dụng |
| Stop Economical | Có | Có cho đến khi Start | Cloud disk và private IP giữ | Compute được thu hồi, có thể khó Start lại, static public IP bị thu hồi |
| Start | Có | Service cần thời gian khởi động | Dữ liệu còn trên các đĩa đã giữ | Cần health check sau boot; startup có thể thất bại |
| Change Instance Type | Có | Thường cần Stop/Restart | Thường giữ image, app, dữ liệu | Cần tương thích family/zone, quota, driver |
| Release | Không | Ngừng vĩnh viễn trên instance đó | Tùy thuộc đĩa nào xóa cùng instance; local disk bị mất | Không thể lấy lại instance đã release |

**Release không tương đương Stop.** Khi chỉ cần tạm ngưng workload, phải quyết định chế độ dừng. Khi dự án kết thúc, phải lên kế hoạch thu hồi cả instance lẫn các nguồn lực tính phí còn lại.

## 3. Thay đổi instance type: vCPU và RAM

Một **instance type** là tổ hợp được định nghĩa sẵn, ví dụ một dòng general-purpose có 2 vCPU và 8 GiB RAM hoặc dòng khác có tỷ lệ CPU/RAM, hiệu năng mạng/đĩa khác. Theo thiết kế ECS, **không thể tự tăng riêng 1 vCPU mà giữ nguyên mọi thành phần**: phải chọn một instance type được hỗ trợ.

### 3.1. Khi nào đổi cấu hình?

| Dấu hiệu | Giả thuyết | Thao tác nên cân nhắc |
|---|---|---|
| CPU thường xuyên trên ngưỡng, latency tăng | Thiếu năng lực tính toán | Profile ứng dụng, tối ưu hoặc nâng instance type |
| Memory gần cạn, OOM killer/JVM crash | Thiếu RAM hoặc memory leak | Phân tích heap, sửa leak; tăng RAM nếu cần |
| IOPS/băng thông đĩa bị giới hạn | Disk hoặc instance I/O cap thấp | Đo giới hạn cả disk và instance; đổi disk/type phù hợp |
| Không dùng hết tài nguyên dài hạn | Provision quá lớn | Đo theo giờ cao điểm, đổi xuống size nhỏ hơn |
| Nhiều request không xử lý kịp, một máy là điểm lỗi duy nhất | Hạn chế scale dọc và tính sẵn sàng | Cân nhắc thêm ECS/ALB/Auto Scaling thay vì chỉ tăng size |

Việc tăng vCPU/RAM **không tự động giải quyết** bottleneck ở database, external API, locking, thread pool hoặc memory leak. Đọc CloudMonitor, log ứng dụng và đo P95/P99 latency trước khi quyết định.

### 3.2. Pay-as-you-go và subscription khác nhau

| Điểm | Pay-as-you-go | Subscription |
|---|---|---|
| Quy trình đổi type | Thường dừng instance rồi thay type và khởi động lại | Có luồng upgrade/downgrade và yêu cầu restart để hiệu lực |
| Tình trạng hợp lệ | Running hoặc Stopped theo điều kiện; không phải Spot cho hướng dẫn thông thường | Running hoặc Stopped, có giới hạn family, kỳ thanh toán và khuyến mại |
| Phí sau thay đổi | Theo type mới từ thời điểm tính phí áp dụng | Có phần chênh lệch, kỳ hạn, quy tắc nâng/hạ và ưu đãi |
| Tính sẵn sàng tài nguyên | Type mới phải khả dụng ở zone, đúng family | Type mới phải nằm trong danh sách được hỗ trợ, đúng điều kiện đơn hàng |
| Rủi ro gián đoạn | Stop/Start trong khi thay đổi | Có restart để kích hoạt, một số thao tác được lên lịch |

**Quy tắc:** xác nhận type đang dùng, family, zone, billing method và trạng thái trước khi mở Console. Danh sách lựa chọn trên giao diện cấu hình là nguồn kiểm tra khả dụng tại thời điểm thao tác. Không giả định mọi type có thể chuyển chéo mọi thế hệ, mọi zone hoặc mọi phương thức thanh toán.

### 3.3. Các ràng buộc tương thích

Khi đổi thế hệ ECS (ví dụ từ loại dùng Virtio sang instance thế hệ có thiết bị NVMe), tên disk trong hệ điều hành có thể đổi. Các cấu hình **/etc/fstab**, script bootstrap hoặc ứng dụng trỏ cố định **/dev/vdb** có thể thất bại sau reboot. Thay vì ghi cứng device name, nên dùng **filesystem UUID** hoặc cơ chế định danh ổn định phù hợp.

Cần kiểm tra thêm:

- Image và OS có hỗ trợ target instance type, driver hoặc kiến trúc CPU không?
- Ứng dụng có ràng buộc license theo core, NIC, hardware ID hay không?
- Instance type mới có khác giới hạn network bandwidth, PPS, kết nối, disk IOPS không?
- GPU/local disk/kiến trúc bare metal có giới hạn riêng không?
- Security Group, ENI, private IP, metadata/role và gắn data disk có giữ nguyên theo chuyển đổi cụ thể không?
- Thay đổi này có khiến Terraform/IaC dự kiến **replace** instance thay vì in-place modification không?

**Đừng dùng thay instance type như cách mặc định để đổi region.** Việc di chuyển qua region hoặc account thường yêu cầu tạo nguồn lực mới và chuyển image/dữ liệu, với kế hoạch network/DNS riêng.

## 4. Đổi cloud disk: dung lượng khác với filesystem và hiệu năng

ECS thường có **system disk** chứa OS và **data disk** chứa dữ liệu ứng dụng. Mở rộng dung lượng disk không đồng nghĩa Linux/Windows thấy ngay dung lượng sử dụng được.

### 4.1. Hai lớp phải mở rộng

1. **Cloud disk capacity**: tăng dung lượng trong ECS Console/API (ví dụ 40 GiB → 80 GiB). Disk loại thông thường **chỉ hỗ trợ tăng**, không thể thu nhỏ trực tiếp.
2. **Partition + filesystem**: sau khi ECS có disk lớn hơn, OS vẫn có phân vùng/filesystem kích cỡ cũ cho đến khi được mở rộng. Có thể dùng Cloud Assistant trên OS được hỗ trợ hoặc thao tác có kiểm soát bằng công cụ quản trị disk.

~~~mermaid
flowchart LR
    D["ECS Cloud Disk\n40 GiB"] --> EXPAND["Resize disk trên Console\n80 GiB"]
    EXPAND --> P["OS: phân vùng có thể vẫn 40 GiB"]
    P --> FS["Mở rộng partition / LVM / filesystem"]
    FS --> DONE["Ứng dụng dùng được dung lượng mới"]
~~~

Trước khi resize: xác nhận disk ID, phân vùng đúng, loại filesystem, LVM/RAID, snapshot đầy đủ và ảnh hưởng đến workload. Không chạy lệnh chỉnh phân vùng khi chưa nhận diện chắc chắn thiết bị.

Ví dụ **chỉ đọc để khảo sát** trên Linux:

~~~bash
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINT,UUID
df -hT
findmnt
sudo blkid
~~~

Nếu hệ thống dùng ext4, XFS, LVM hoặc partition NVMe, cách mở rộng khác nhau. Một số kernel/OS cũ yêu cầu **offline resize** hoặc restart. Với Windows, cần rescan disk và **Extend Volume** trong Disk Management khi phân vùng phù hợp.

### 4.2. Tăng dung lượng chưa chắc tăng tốc độ

Hiệu năng I/O phụ thuộc **loại disk, performance level, dung lượng, giới hạn IOPS/throughput của instance type** và ứng dụng. Nếu instance type giới hạn IOPS thấp hơn khả năng disk, chỉ nâng ESSD level chưa chắc giúp nhanh hơn. Đo latency I/O, queue depth, throughput và mức cap thực tế trước khi tăng cấu hình.

**Snapshot trước resize** giúp khôi phục một trạng thái gần thời điểm thao tác, nhưng không phải cơ chế đảm bảo tính nhất quán transaction của một cơ sở dữ liệu đang ghi liên tục. Với dữ liệu quan trọng, cần backup ứng dụng hoặc cơ chế DB-aware backup và xác minh khôi phục.

## 5. Thay image hoặc hệ điều hành có rủi ro lớn hơn đổi CPU

Một thay đổi image/OS có thể là **OS migration**, **replace system disk** hoặc **re-initialize disk**; không nên gộp chúng thành cùng một thao tác.

| Thao tác | Dữ liệu system disk | Dữ liệu data disk | Ảnh hưởng |
|---|---|---|---|
| Đổi instance type | Thông thường giữ | Thông thường giữ | Cần reboot và xác minh driver/dịch vụ |
| OS migration theo công cụ được hỗ trợ | Mục tiêu là giữ dữ liệu theo điều kiện migration | Phụ thuộc kịch bản | Cần kiểm chứng OS/app trước/sau |
| Replace system disk / Replace Operating System | **System disk cũ được release, dữ liệu bị xóa** | Thường giữ nhưng cần remount và đánh giá tương thích | Phải redeploy app, backup trước |
| Re-initialize system disk | Khôi phục về trạng thái image ban đầu, mất thay đổi sau tạo | Thường giữ | Không thể coi là restart |

Ví dụ máy Java lưu tệp upload ở **/var/uploads** trên system disk. Nếu replace system disk mà chưa chuyển sang OSS/data disk hoặc chưa backup, tệp có thể mất vĩnh viễn. Snapshot system disk trước thay OS là điều kiện chuẩn bị quan trọng; snapshot cũ không được dùng như nút rollback trực tiếp lên system disk mới trong mọi trường hợp.

**Nguyên tắc vận hành:** cấu hình OS và ứng dụng nên được tái tạo từ script/image/IaC; dữ liệu nghiệp vụ quan trọng nên nằm trên dịch vụ lưu trữ có backup và chính sách retention riêng, chẳng hạn RDS, OSS hoặc cloud disk được quản lý đúng vòng đời.
## 6. Dừng ECS: Standard Mode và Economical Mode

Khi chọn **Stop** trên ECS Console, Alibaba Cloud cho phép chọn phương thức dừng và, với instance đủ điều kiện, **Stop Mode**. Đây là hai quyết định khác nhau:

- **Stopped By = Stop**: yêu cầu hệ điều hành tắt theo quy trình bình thường.
- **Stopped By = Force Stop**: ngắt máy cưỡng bức, tương tự cắt nguồn; có nguy cơ mất dữ liệu chưa flush và hỏng filesystem.
- **Stop Mode = Standard Mode**: giữ lại tài nguyên compute trong khi dừng; vẫn tính phí tương ứng theo hợp đồng/loại tài nguyên.
- **Stop Mode = Economical Mode** (trước đây có tên *No Fees for Stopped Instances*): thu hồi một số tài nguyên tính toán để giảm chi phí, nhưng tạo rủi ro về capacity và public IP.

### 6.1. So sánh tài nguyên giữ lại khi dừng

| Thành phần | Standard Mode | Economical Mode đủ điều kiện |
|---|---|---|
| ECS instance ID | Giữ | Giữ |
| vCPU/RAM/GPU/FPGA capacity | Giữ quyền sử dụng capacity | Thu hồi; khi Start phải xin lại |
| Private IP | Giữ | Giữ |
| Static/system-assigned public IP | Giữ | **Thu hồi**; Start có thể cấp IP khác |
| EIP liên kết | Giữ và có thể còn tính phí | Giữ và có thể còn tính phí |
| System/data cloud disks | Giữ và tính phí theo thuộc tính | Giữ và tiếp tục tính phí |
| Snapshots | Giữ theo retention | Giữ theo retention, phí riêng |
| Image license | Có thể tiếp tục tính phí | Một số phí license dừng theo chính sách |
| Dịch vụ ứng dụng | Ngừng phục vụ | Ngừng phục vụ |
| Tính chắc chắn Start lại | Compute được giữ, ít rủi ro hết capacity | **Có thể không có capacity đúng type khi Start** |

**Economical Mode chỉ hỗ trợ các instance thuộc loại/điều kiện cho phép**, điển hình pay-as-you-go VPC, kể cả một số Spot instance; các loại máy dùng local disk hoặc persistent memory có thể không hỗ trợ. Phải xác minh trên Console và tài liệu của instance type đang dùng.

### 6.2. Tác động đối với địa chỉ mạng

**Private IP** trên VPC vẫn được giữ qua stop/start thông thường theo tài liệu ECS. Tuy nhiên, nếu ECS dùng **static public IPv4 được hệ thống gán trực tiếp**, dừng bằng Economical Mode sẽ giải phóng địa chỉ này. Lần Start sau có thể nhận **public IPv4 khác**.

Hệ quả:

1. Một DNS A record trỏ trực tiếp public IP cũ sẽ trỏ sai.
2. Đối tác whitelist public IP cũ có thể từ chối kết nối.
3. Script hoặc client gắn cứng public IP sẽ không tìm được server.
4. Monitoring/alert nếu gắn trực tiếp IP có thể phát cảnh báo sai.
5. Chuyển IP không thay thế việc kiểm tra Security Group, route, TLS và ứng dụng sau Start.

Với workload cần địa chỉ public có thể quản lý ổn định, cân nhắc **Elastic IP Address (EIP)**. EIP là tài nguyên riêng nên vẫn có thể phát sinh phí khi ECS dừng. Với ứng dụng nhiều node, nên đưa public traffic qua **ALB/NLB**, không cho client trỏ trực tiếp một ECS duy nhất.

### 6.3. Dừng bằng lệnh trong hệ điều hành có giống Economical Mode không?

Không. Chạy lệnh **shutdown** bên trong Linux/Windows không tự động kích hoạt Economical Mode. Để áp dụng chế độ tính phí này, phải chọn Stop Mode qua **ECS Console**, API hoặc cơ chế tự động hóa được hỗ trợ.

Ví dụ lệnh bên trong OS:

~~~bash
# Linux: kiểm tra tình trạng dịch vụ trước khi ra lệnh dừng.
systemctl status shop-api.service
sudo shutdown -h now
~~~

Lệnh này chỉ minh họa cách tắt OS. Không chạy trên máy production khi chưa có lịch bảo trì hoặc phương án xử lý request đang chạy. Muốn tiết kiệm compute pay-as-you-go theo Economical Mode, dùng thao tác dừng được ECS hỗ trợ và xác nhận lựa chọn chế độ tại thời điểm gọi.

### 6.4. Điều kiện không thể bỏ qua khi muốn tiết kiệm chi phí

Economical Mode giải phóng vCPU/RAM, nên một ECS có thể **không Start lại được do hết loại máy trong zone**, chẳng hạn lỗi **OperationDenied.NoStock**. Vì vậy không chọn chế độ này cho workload không có phương án khôi phục hoặc cần bảo đảm khởi động ngay tại một thời điểm cố định.

Các trường hợp phù hợp hơn:

- Máy dev/staging chỉ chạy giờ làm việc.
- Máy thử nghiệm dài ngày và thời gian Start linh hoạt.
- Worker stateless có thể tạo lại bằng image/IaC nếu type thiếu hàng.
- Sandbox có lịch dừng ban đêm và người chịu trách nhiệm xử lý lỗi Start.

Các trường hợp cần cân nhắc kỹ:

- API production chỉ có một node.
- Máy lưu phiên, file hoặc hàng đợi quan trọng chỉ trong RAM/local disk.
- Dịch vụ đối tác yêu cầu public IP ổn định nhưng dùng system-assigned IP.
- Hệ thống cần hồi phục trong vài phút với RTO nghiêm ngặt.

## 7. Tính phí sau Restart, Stop và Release

**Không đồng nhất trạng thái Stopped với hết tính phí.** Chi phí ECS thường gồm instance type, system/data disk, public bandwidth/EIP, image license, snapshot, lưu lượng và các dịch vụ gắn kèm.

| Thành phần chi phí | Running | Stop Standard | Stop Economical | Release |
|---|---|---|---|---|
| Compute pay-as-you-go | Có | Thường vẫn có | **Dừng tính phí compute** theo điều kiện | Không còn tính cho instance đã release |
| Subscription ECS | Đã trả theo kỳ | Kỳ hạn không thay đổi | Không dùng theo mô hình tương tự pay-as-you-go | Theo chính sách hết hạn/hủy, không hoàn phí mặc định |
| System/data disk được giữ | Có | Có | Có | Disk giữ lại vẫn có phí; disk xóa theo instance thì không còn |
| EIP độc lập | Có theo cấu hình | Có thể vẫn có | Có thể vẫn có | EIP giữ lại vẫn có phí |
| Snapshot | Theo dung lượng lưu | Vẫn có | Vẫn có | Snapshot giữ lại vẫn có phí |
| Public outbound traffic | Có khi sử dụng | Thường không có vì máy dừng | Không có từ máy dừng | Không có từ instance đã release |

Chi tiết phụ thuộc billing method, region, cấu hình EIP, disk và chính sách thanh toán hiện hành. Đối với pay-as-you-go, **Stop Standard** giữ compute và phí liên quan; **Economical** có thể dừng phí compute/image license và system-assigned public bandwidth, nhưng **disk/EIP/snapshot vẫn còn phí**. Dừng subscription instance không làm kỳ hạn đã trả ngắn lại.

### 7.1. Tại sao sau Release vẫn có hóa đơn?

Khi release ECS, một số tài nguyên liên quan có vòng đời độc lập:

- **Independent data disk** không chọn xóa cùng instance có thể được detach và giữ.
- **EIP** có thể disassociate và vẫn tồn tại.
- **Manual snapshots** có retention riêng.
- **OSS bucket**, RDS, SLS, ALB, NAT Gateway, DNS và các dịch vụ khác không bị xóa chỉ vì ECS hết tồn tại.
- Một số bản ghi hóa đơn có độ trễ nên cần so sánh thời gian tiêu thụ với kỳ hiển thị, không kết luận toàn bộ charges là mới phát sinh.

Luồng kiểm tra là **instance ID → disk IDs → EIP allocation ID → snapshots → các dịch vụ phụ thuộc → billing details**. Ghi rõ thứ nào được giữ vì nhu cầu backup và ai chịu phí lưu giữ.

## 8. Restart và Force Restart: bảo đảm dữ liệu và ứng dụng

**Restart ECS** có thể cần để áp dụng instance type mới, hostname hoặc một số thay đổi hạ tầng. Theo tài liệu ECS, **reboot bên trong OS không tương đương Restart từ Console/API** khi thay đổi nền tảng chưa được kích hoạt. Cần thực hiện phương pháp mà chính thao tác cấu hình yêu cầu.

### 8.1. Rủi ro khi restart

- Mọi request đang xử lý trên ECS có thể bị ngắt.
- Kết nối TCP, WebSocket, gRPC stream và session ở RAM mất hiệu lực.
- Job nền, lịch chạy và message consumer có thể bị dừng ở giữa giao dịch.
- Dữ liệu còn trong buffer/cache bộ nhớ chưa ghi xuống disk có thể mất nếu restart cưỡng bức.
- Ứng dụng cần thời gian boot, kết nối RDS/Redis và warm up trước khi healthy.
- Nếu hệ thống chỉ có một ECS, sự kiện restart là downtime cho toàn bộ dịch vụ.

### 8.2. Shutdown có trật tự

~~~mermaid
flowchart TD
    NOTICE["Xác nhận change window và người chịu trách nhiệm"] --> DRAIN["Ngừng nhận request mới / drain ALB backend"]
    DRAIN --> WAIT["Đợi request, job và transaction đang chạy hoàn tất"]
    WAIT --> SAVE["Flush log, checkpoint, xác nhận backup"]
    SAVE --> STOP["Restart / Stop ECS qua đúng phương thức"]
    STOP --> BOOT["Start / chờ Running và OS boot"]
    BOOT --> APP["Xác minh app ready, DB, filesystem, metrics"]
    APP --> TRAFFIC["Cho backend nhận traffic lại"]
~~~

Ở ứng dụng Java/Spring Boot dùng systemd, nên cấu hình tự khởi động:

~~~ini
[Unit]
Description=Shop API
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=shop
WorkingDirectory=/opt/shop
ExecStart=/usr/bin/java -jar /opt/shop/shop-api.jar
Restart=on-failure
RestartSec=5
TimeoutStopSec=60

[Install]
WantedBy=multi-user.target
~~~

Đây là mẫu tối giản, cần điều chỉnh runtime, JVM options, secret, user và security hardening cho môi trường thật. **systemd enabled** giúp process tự khởi động nhưng chưa đảm bảo RDS đã sẵn sàng hoặc API healthy. Nên kết hợp readiness check và retry có giới hạn.

Nếu dùng Spring Boot, có thể bật **graceful shutdown** để cho các request đang xử lý có thời gian hoàn tất:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=30s
management.endpoints.web.exposure.include=health,info
management.endpoint.health.probes.enabled=true
~~~

Tuy nhiên timeout trong ứng dụng, systemd và load balancer phải tương thích; một cấu hình TimeoutStopSec quá ngắn sẽ cắt ngang thời gian graceful shutdown. Với job/consumer, cần bảo đảm retry/idempotency và xác nhận message sau khi xử lý thành công, tránh mất hoặc xử lý trùng.

### 8.3. Phân biệt Normal và Force

**Normal Restart/Stop** cho OS và service cơ hội giải phóng tài nguyên, flush disk, đóng transaction. **Force Restart/Stop** tương tự cúp điện: dùng khi OS treo và phương thức bình thường không thể thực hiện sau khi đã cân nhắc rủi ro.

Không dùng Force như “mẹo tăng tốc triển khai”. Trước khi chọn Force trên máy stateful cần đánh giá backup, corruption recovery và thời gian khôi phục. Sau Force, kiểm tra journal/filesystem, DB integrity, application logs và transaction.

## 9. Tác động lên dịch vụ và kiến trúc xung quanh

### 9.1. ECS chạy web/API một node

Client trỏ trực tiếp vào một ECS có nghĩa reboot/stop gây **mất endpoint** trong khoảng thời gian ngừng và boot. DNS vẫn có thể phân giải, nhưng TCP/HTTP sẽ timeout hoặc connection refused; một số client có retry gây trùng thao tác nếu API không idempotent.

Nếu mục tiêu giảm downtime:

- Chạy **ít nhất hai instance ở các zone phù hợp**, đặt sau ALB/NLB với health check.
- Dùng **rolling change**: nâng cấp node A sau khi drain, xác minh rồi mới đổi node B.
- Với thay đổi instance type lớn hoặc rủi ro cao, **tạo node mới** từ image/IaC, chuyển traffic rồi retire node cũ.
- Tránh đặt state người dùng chỉ trong RAM từng node; dùng store bên ngoài hoặc session strategy phù hợp.
- Cấu hình health check kiểm tra khả năng xử lý thật, không chỉ “cổng TCP đang mở”.

### 9.2. ECS và ALB

Khi ECS là backend của ALB:

1. Xác định ECS hoặc IP nào nằm trong server group.
2. Ngừng phân phối request mới tới backend cần bảo trì bằng quy trình drain/disable.
3. Đợi connection draining hoặc thời gian hoàn tất request.
4. Thực hiện Stop/Restart/Resize.
5. Khi node Running, kiểm tra service listening, readiness và ALB backend healthy.
6. Chỉ đưa node trở lại nhận traffic sau khi mọi kiểm tra đạt.

Không giả định ALB tự bảo đảm zero downtime nếu chỉ có một backend, cấu hình health check quá lỏng hoặc các backend đều bị dừng cùng lúc.

### 9.3. ECS, RDS và dữ liệu stateful

Thay đổi ECS app không làm RDS tự động dừng, nhưng ứng dụng bị ngắt giữa giao dịch có thể gây:

- transaction rollback ở database;
- connection pool cũ bị mất, cần tạo lại;
- job đang chạy bị xử lý lại hoặc mất nếu không có cơ chế durable queue;
- file tạm trong OS không được đồng bộ;
- trạng thái application cache chưa được flush.

Thiết kế đúng là dùng transaction, idempotency key, durable queue/outbox khi cần, timeout và cơ chế retry có backoff. Nếu ECS **chính là máy chứa database tự quản trị**, phải có backup và quy trình nhất quán DB riêng trước khi snapshot/restart, cùng kế hoạch khôi phục.

### 9.4. ECS, OSS, container, Auto Scaling và sự kiện

- **OSS** độc lập với ECS; object đã ghi và xác nhận hoàn tất vẫn tồn tại khi ECS dừng. Upload đang dang dở hoặc job xử lý ảnh đang chạy có thể bị gián đoạn, nên lưu tiến độ/checkpoint.
- **ACK container** chạy trên worker ECS: dừng một node ảnh hưởng mọi pod đang đặt trên node đó. Nên drain node qua cơ chế Kubernetes, xét PodDisruptionBudget, replica, persistent volume và khả năng lịch lại pod.
- **Auto Scaling Group** có thể phát hiện instance không healthy và thay thế; thao tác stop thủ công có thể làm instance bị đưa khỏi nhóm hoặc kích hoạt chính sách bổ sung. Cần phối hợp thao tác bảo trì với nhóm Auto Scaling và cooldown/lifecycle hook.
- **Event-driven workers**: message đang xử lý phải có cơ chế retry và idempotency. Tắt ECS chỉ dừng consumer, không nhất thiết làm queue hoặc event source dừng nhận message.
- **EIP và NAT**: thay đổi public IP có thể làm đối tác mất whitelist; các workload outbound phụ thuộc IP cố định cần kế hoạch kiểm soát egress.

### 9.5. Ma trận ảnh hưởng theo loại workload

| Workload | Restart/Stop tác động | Chuẩn bị tối thiểu |
|---|---|---|
| Stateless HTTP API có nhiều replica | Một backend tạm không healthy | Drain, còn đủ replica, readiness |
| HTTP API duy nhất | Toàn hệ thống ngừng nhận request | Maintenance window hoặc tạo node thứ hai |
| Batch worker đọc queue | Dở dang job, retry | Checkpoint, ack sau commit, idempotent |
| Database chạy trực tiếp trên ECS | Gián đoạn ghi và nguy cơ corruption nếu Force | DB-aware backup, graceful shutdown, recovery plan |
| ACK worker node | Pod bị ảnh hưởng, phải reschedule | Drain, PDB, capacity đủ |
| Bastion/management host | Mất đường quản trị đang dùng | Đường truy cập thay thế, kiểm tra IAM/VPC |
| Máy dev/staging | Người dùng phát triển tạm ngưng | Thông báo, Economical Mode nếu phù hợp |
| ECS với IP public tĩnh | Có thể đổi IP khi Economical Stop | EIP hoặc thông báo thay DNS/allowlist |
## 10. Runbook thay đổi cấu hình ECS an toàn

Đối với production, thay đổi ECS phải được quản lý như một **change** có thể kiểm tra. Bản kế hoạch cần nêu rõ rủi ro, thời gian, tác động và cách khôi phục trước khi bấm nút trên Console.

### 10.1. Bước 1 — Xác nhận phạm vi

Thu thập thông tin:

| Trường | Ví dụ | Vì sao cần |
|---|---|---|
| Ticket và owner | CHG-2026-108, team-commerce | Truy vết phê duyệt |
| Instance ID | i-xxxx (minh họa) | Tránh thao tác nhầm máy |
| Region, zone | ap-southeast-1, zone được hỗ trợ | Chọn đúng tài nguyên, kiểm tra khả dụng type |
| Billing method | Pay-as-you-go | Chọn đúng cách đổi type và Stop Mode |
| Type hiện tại và đích | 2 vCPU/4 GiB → 4 vCPU/8 GiB | Xác định hiệu quả và phí |
| Disks | System disk, data disk IDs | Xác định backup và dữ liệu |
| Network | VPC, vSwitch, private IP, public IP/EIP | Đánh giá DNS/allowlist |
| Liên kết | ALB server group, RDS, OSS, queue | Xác định dependency và drain |
| Downtime | 5–15 phút là kỳ vọng nội bộ, cần đo lại | Thống nhất service window, không cam kết thời lượng máy sẽ restart |
| Rollback | Type cũ còn available; image/snapshot; blue/green | Phục hồi nếu lỗi |
| Chỉ số xác minh | 5xx, health, latency, CPU/RAM, error logs | Kết luận thay đổi thành công |

**Không sử dụng thời lượng restart trong bảng như SLA của Alibaba Cloud.** Thực tế phụ thuộc OS, workload, cấu hình, image và trạng thái tài nguyên.

### 10.2. Bước 2 — Chẩn đoán nguyên nhân cần thay đổi

Trước khi tăng kích cỡ, thu thập dữ liệu trong giờ bình thường và cao điểm:

- CloudMonitor: CPU, memory (nếu agent/metric hỗ trợ), disk IOPS/latency, network throughput.
- Ứng dụng: RPS, p95/p99, JVM GC pause, heap, error rate, thread pool saturation.
- RDS: connection usage, query latency, slow query, lock contention.
- ALB: backend healthy, target response time, 4xx/5xx.
- Chi phí: giờ sử dụng, instance/disk/bandwidth, budget còn lại.

Ví dụ thấy CPU 20%, RAM 90% nhưng heap có leak thì nâng cả CPU/RAM có thể chỉ trì hoãn lỗi. Nếu CPU 85% trong 10 phút vào cuối ngày nhưng latency vẫn tốt, chưa chắc cần nâng ngay. Một thay đổi tốt có **giả thuyết đo được**, ví dụ “tăng RAM để tránh OOM khi lượng truy cập đạt 300 RPS” và một chỉ số để xác minh giả thuyết.

### 10.3. Bước 3 — Chuẩn bị backup và khả năng phục hồi

1. Xác định dữ liệu nằm ở cloud disk, local disk, OSS, RDS hoặc bộ nhớ.
2. Kiểm tra **snapshot mới** của system/data disk theo yêu cầu, có phí và thời gian hoàn tất.
3. Với database hoặc file đang ghi, thực hiện backup nhất quán ứng dụng và đánh giá khả năng restore; không chỉ dựa vào snapshot ở thời điểm ghi.
4. Lưu cấu hình IaC, image, package/application version, cấu hình service và secrets trong hệ thống an toàn.
5. Xác nhận target instance type thực sự có thể chọn, đủ quota và tương thích OS/driver.
6. Xác nhận đường quản trị thay thế, ví dụ ECS Workbench hoặc Session Manager được ủy quyền.
7. Lập phương án dừng và khôi phục traffic, thời điểm rollback, người quyết định.

### 10.4. Bước 4 — Thực hiện thay đổi

Ví dụ **đổi instance type của pay-as-you-go ECS** bằng Console:

1. Vào **ECS Console → Instances**, chọn đúng region và instance ID.
2. Chọn **All Actions → Upgrade/Downgrade → Change Instance Type** (tên menu có thể đổi).
3. Chọn type đích nằm trong danh sách tương thích và xem chi phí dự kiến.
4. Nếu ECS đang Running, sau khi drain ứng dụng, thực hiện **Stop** theo luồng được giao diện yêu cầu; với thay instance type thường chọn **Standard Mode** để giữ compute và giảm rủi ro không Start được do thiếu capacity.
5. Xác nhận instance chuyển về **Stopped**, thực hiện thay type theo hướng dẫn.
6. Chọn **Start**, đợi trạng thái **Running**, kiểm tra OS, device, disk mount và application.
7. Chạy smoke test, xem health/metric và chỉ trả traffic về node khi kiểm tra đạt.

Với **subscription ECS**, Console có thể cho đặt lịch restart hoặc yêu cầu stop và start tùy thao tác nâng/hạ cấu hình; phí và thời điểm hiệu lực khác pay-as-you-go. Chọn đúng luồng tương ứng, lưu xác nhận đơn hàng và sự kiện yêu cầu restart. Theo tài liệu, có thay đổi chỉ có hiệu lực sau khi Restart ECS qua Console/API; reboot nội bộ OS có thể không áp dụng đầy đủ thay đổi nền tảng.

### 10.5. Bước 5 — Xác minh sau thay đổi

Không kết thúc chỉ vì giao diện ghi **Running**. Một bảng kiểm nên gồm:

| Kiểm tra | Cách kiểm tra | Thành công khi |
|---|---|---|
| ECS status | Console/DescribeInstanceStatus | Running và không còn tác vụ thay đổi |
| CPU/RAM | lscpu, free -h, Get-CimInstance trên Windows | OS nhận cấu hình dự kiến |
| Disk | lsblk, df -hT, Disk Management | Disk, partition, filesystem đúng và mount được |
| Network | ip addr, route, DNS, EIP, SG | Đường truy cập giữ đúng theo thiết kế |
| App process | systemctl/Task Manager, log ứng dụng | Process ổn định, không crash loop |
| Health | GET readiness hoặc ALB health | Backend healthy |
| Data dependencies | Kết nối RDS, OSS API, queue | Các chức năng nghiệp vụ thiết yếu chạy |
| User journey | Smoke test login, xem sản phẩm, tạo đơn giả lập | Không lỗi 5xx/corruption, không gửi giao dịch thật |
| Performance | CPU/RAM, p95 latency, GC, RPS | Đạt tiêu chí thay đổi |
| Billing | Trang chi phí theo instance ID/resource | Type/phí mới phù hợp dự toán |

Một ECS có type mới nhưng **/etc/fstab sai device name** có thể không boot thành công. Một ECS đã boot nhưng Java process không có tự khởi động sẽ trả lỗi ứng dụng. Các kiểm tra phải đi từ hạ tầng đến nghiệp vụ.

### 10.6. Bước 6 — Quan sát và đóng change

Theo dõi trong khoảng thời gian hợp lý sau khi bật traffic: error rate, latency, CPU/RAM, I/O, network, bộ nhớ JVM, database connection, log và chi phí. Khi lỗi vượt ngưỡng đã định, áp dụng rollback/khắc phục theo runbook. Chỉ đánh dấu **Completed** khi tiêu chí đo được thỏa mãn và nhóm vận hành nhận bàn giao.

## 11. Quy trình tạm dừng và khởi động lại môi trường dev/staging

Tình huống: một ECS pay-as-you-go chạy bản staging, chỉ cần hoạt động từ 09:00 đến 18:00 các ngày làm việc. Nhóm muốn tiết kiệm chi phí nhưng không mất dữ liệu.

### 11.1. Đánh giá trước khi dùng Economical Mode

- ECS thuộc VPC, type hỗ trợ mode và không bị ràng buộc local disk/persistent memory.
- Dữ liệu quan trọng nằm trên cloud disk/OSS/RDS, đã có backup.
- Không có user production phụ thuộc thời gian Start chính xác.
- Public endpoint không dựa vào system-assigned public IP sẽ thay đổi khi Start lại.
- Có chiến lược xử lý **NoStock** hoặc đổi sang một type hợp lệ khác.
- Không có job cố định chạy ban đêm sẽ bị bỏ lỡ.
- Các thành phần tính phí khác như RDS, EIP, snapshot, ALB, OSS vẫn được tính riêng.

### 11.2. Chạy dừng máy có kiểm soát

1. Thông báo người dùng staging về giờ gián đoạn; vô hiệu hóa pipeline test đang chạy.
2. Xác minh backup, ứng dụng hoàn thành request đang xử lý và ghi log.
3. Trong ECS Console, chọn **Stop → Normal Stop → Economical Mode** khi đủ điều kiện.
4. Theo dõi chuyển **Running → Stopping → Stopped**.
5. Xác nhận compute không còn được tính theo mode được áp dụng, đồng thời ghi danh sách disk/EIP/snapshot vẫn tính phí.
6. Cấu hình task khởi động dự kiến và kênh cảnh báo nếu Start lỗi.

Alibaba Cloud **CloudOps Orchestration Service (OOS)** hỗ trợ lịch bật/tắt ECS có nhãn tag nhất định. Có thể đặt lịch vận hành cho môi trường không production, nhưng cần kiểm tra múi giờ của task, quyền RAM, danh sách instance được chọn và điều kiện Stop Mode.

### 11.3. Quy trình Start lại

1. Gọi Start qua Console/OOS/API; nếu lỗi NoStock, kiểm tra capacity/type tại zone và phương án thay thế.
2. Đợi Running, đăng nhập OS, xác nhận systemd service đã start.
3. Kiểm tra private IP và public IP; cập nhật DNS/allowlist chỉ khi cấu hình yêu cầu.
4. Chạy health/readiness và smoke test staging.
5. Chỉ mở lại pipeline test khi đạt tiêu chí và log đã về nơi giám sát.

**Kịch bản dự phòng:** nếu chưa thể Start do không đủ tài nguyên, không lặp retry vô hạn. Chuyển sang phương án instance type khả dụng hoặc tạo máy thay thế từ image/backup theo kế hoạch, và thông báo thay đổi endpoint.

## 12. Tự động hóa và API: đừng coi lệnh gửi thành công là thao tác đã kết thúc

Các API ECS thường có dạng bất đồng bộ:

| API/thao tác | Mục đích | Kiểm tra sau lệnh |
|---|---|---|
| DescribeInstances / DescribeInstanceStatus | Đọc trạng thái và thông tin instance | Instance đúng ID/region và trạng thái |
| StopInstance / StopInstances | Dừng máy, có thể chọn mode | Poll tới Stopped |
| StartInstance / StartInstances | Bật máy | Poll tới Running rồi application health |
| RebootInstance / RebootInstances | Reboot ECS | Đợi trạng thái, OS và app ổn định |
| ModifyInstanceSpec | Đổi type/thuộc tính hỗ trợ | Kiểm tra áp dụng sau Stop/Restart phù hợp |
| ResizeDisk | Tăng cloud disk capacity | Xác nhận disk rồi mở rộng filesystem |
| CreateSnapshot | Sao lưu snapshot cloud disk | Đợi snapshot hoàn tất và kiểm tra recovery plan |
| DeleteInstance | Release ECS | Đảm bảo mục tiêu, backup và resource retention trước khi xóa |

Ví dụ giả mã điều phối, **không phải lệnh API copy/paste**:

~~~text
instance = describe_instance(account, region, instance_id)
assert instance.owner == approved_owner
assert change_approved and backup_verified
assert target_type in compatible_types(instance)

drain_traffic(instance)
wait_inflight_requests(timeout=300)
verify_app_quiesced_and_backup()

if instance.billing == "PayAsYouGo":
    stop_instance(instance_id, mode="STANDARD")
    wait_until_instance_state("Stopped")
    change_instance_type(target_type)
    start_instance(instance_id)
else:
    submit_change_following_subscription_flow(target_type)
    restart_via_ecs_when_required()

wait_until_instance_state("Running")
verify_os_cpu_memory_disks_network()
verify_application_readiness()
verify_rds_oss_dependencies()

if all_checks_pass:
    return_traffic(instance)
    monitor_metrics()
else:
    execute_prepared_rollback()
~~~

Trong triển khai thật phải thêm timeout, giới hạn retry, logging, chống thao tác trùng, scope RAM tối thiểu, điều kiện billing/type/OS/region và lịch tác động người dùng. **Không retry lệnh tạo, xóa hoặc sửa instance chỉ vì request HTTP timeout**, trước khi kiểm tra trạng thái thực tế của yêu cầu trước đó.

## 13. Rollback và thay máy an toàn

### 13.1. Đổi instance type không đáp ứng mong đợi

Nếu type mới khởi động nhưng ứng dụng không khỏe:

1. Dừng traffic tới node lỗi; ghi log để xác định nguyên nhân.
2. Kiểm tra OS driver, disk naming, systemd, JVM, memory flags, networking và kết nối phụ thuộc.
3. Nếu type mới không tương thích, chọn lại type trước đó khi có thể và theo đúng billing/change flow; đây là **một thay đổi mới có thể phát sinh phí**.
4. Khởi động và thực hiện lại toàn bộ health/smoke test.
5. Nếu vẫn lỗi, tạo instance thay thế từ image/backup hoặc chuyển traffic sang node khỏe có sẵn.

Không xem việc đổi type ngược lại là thao tác rollback tức thời luôn thành công: type cũ có thể không còn hàng, thay đổi có thể yêu cầu stop/reboot và phí có thể thay đổi.

### 13.2. Rollback disk hoặc OS

Rollback cloud disk bằng snapshot có thể đưa **toàn bộ disk về trạng thái ở thời điểm chụp**, làm mất dữ liệu mới ghi sau snapshot. Với system disk, một số cấu hình OS có thể quay về giá trị cũ. Chỉ thực hiện khi đã quyết định dữ liệu nào được phép mất hoặc đã có backup ứng dụng mới hơn.

Nếu chỉ cần lấy lại một vài file, cân nhắc tạo **disk tạm từ snapshot**, gắn vào máy cứu hộ rồi sao chép các file cần thiết. Cách này tránh hoàn nguyên toàn bộ disk chứa dữ liệu cập nhật mới.

Với thay OS bằng replace system disk, **system disk cũ đã release**; phải chuẩn bị cách phục hồi từ snapshot/image và triển khai lại ứng dụng, không dựa vào nút undo.

### 13.3. Blue/green thay vì đổi trực tiếp máy

~~~mermaid
flowchart LR
    LB["ALB"] --> BLUE["Blue: ECS cấu hình cũ"]
    LB -. "Chuyển lưu lượng sau kiểm tra" .-> GREEN["Green: ECS type/image mới"]
    BLUE --> DB["RDS/OSS chung"]
    GREEN --> DB
    GREEN --> HC["Readiness / Smoke test"]
~~~

Tạo một ECS mới từ image và cấu hình mong muốn, kết nối dịch vụ phụ thuộc, chạy test, sau đó chuyển backend/traffic qua ALB. Nếu lỗi, chuyển traffic về ECS cũ đang healthy. Phương pháp này giảm thời gian gián đoạn do resize máy đơn lẻ, đổi lại chi phí vận hành song song và yêu cầu quản lý dữ liệu/schema tương thích.

Nếu ứng dụng có thay đổi schema DB không tương thích backward, rollback traffic không tự động phục hồi dữ liệu/schema. Cần thiết kế migration có tính tương thích và quy trình rollback database riêng.
## 14. Đổi cấu hình mạng và băng thông cũng ảnh hưởng ứng dụng

Thay instance type không phải thay đổi cấu hình duy nhất trên ECS. Các thay đổi **public bandwidth, EIP, private IP, Security Group hoặc ENI** có thể làm kết nối đứt ngay cả khi OS không restart.

| Thao tác | Tác động có thể xảy ra | Kiểm tra quan trọng |
|---|---|---|
| Tăng/giảm public bandwidth | Thay giới hạn outbound/chi phí; giảm quá mức làm timeout | Lưu lượng đỉnh, billing và SLA đối tác |
| Chuyển static public IP thành EIP | Đổi cách quản lý địa chỉ public và hóa đơn | DNS, whitelist, route, security |
| Unbind/rebind EIP | Mất kết nối public tạm thời | Kế hoạch chuyển, IP/port, TTL DNS |
| Sửa Security Group | Có thể chặn SSH, API hoặc RDS ngay | So sánh allowlist và quyền quản trị dự phòng |
| Sửa vSwitch/ENI hoặc route | Có thể đổi đường đi và nguồn IP của ứng dụng | Connectivity hai chiều, DNS, NAT/ALB |
| Sửa DNS record hoặc hostname | Cache DNS khiến client trỏ địa chỉ cũ | TTL, certificate, service discovery |
| Đổi private IP theo chức năng được hỗ trợ | Ảnh hưởng service endpoint và phụ thuộc nội bộ | Ràng buộc ứng dụng, DB allowlist, discovery |

Không nên làm nhiều thay đổi mạng cùng lúc với resize CPU/RAM trừ khi đó là một migration đã thiết kế. Khi xảy ra lỗi, sự tách biệt giúp xác định nguyên nhân. Với ECS dùng private IP làm endpoint trực tiếp, hãy ưu tiên service discovery hoặc ALB khi thích hợp thay vì ghi cứng IP ở nhiều dịch vụ.

### 14.1. Giới hạn giữa mức hạ tầng và mức ứng dụng

Việc tăng băng thông public không giúp database truy vấn nhanh hơn nếu bottleneck ở SQL. Việc thay instance type mạnh hơn không sửa được Security Group chặn cổng tới RDS. Lựa chọn thay đổi đúng dựa vào kết quả đo **latency, throughput, CPU/RAM, disk và network** theo từng lớp.

## 15. Giám sát, sự kiện hệ thống và bảng xử lý lỗi

### 15.1. Tín hiệu cần theo dõi

| Tín hiệu | Nguồn kiểm tra | Phản ứng |
|---|---|---|
| ECS status Stopping/Stopped/Starting | ECS Console/API | Kiểm tra tiến trình và trạng thái mục tiêu |
| CPU, memory, network throughput | CloudMonitor/agent | Đánh giá type mới và lỗi tài nguyên |
| Disk IOPS, latency, space, mount | CloudMonitor, OS tools | Kiểm tra bottleneck và resize filesystem |
| Application 5xx, p95 latency | SLS/APM/app logs/ALB | Xác nhận người dùng bị ảnh hưởng |
| ALB backend unhealthy | ALB console/health check | Drain, giữ traffic ngoài node lỗi |
| OOM, kernel panic, filesystem error | OS journal/serial console | Đánh giá tương thích và nguyên nhân boot |
| Event bảo trì ECS | ECS system events/notifications | Dự kiến restart, cấu hình maintenance behavior |
| ActionTrail thay đổi instance | ActionTrail | Truy vết người hoặc automation gây thay đổi |
| Chi phí compute, disk, EIP | Billing/Cost Analysis | Đối chiếu phí trước và sau thay đổi |

Alibaba Cloud có **system events** cho một số thao tác cấu hình và bảo trì. Ví dụ sự kiện yêu cầu restart để thay đổi instance spec có thể cung cấp thông tin thời gian/tiến độ. Theo tài liệu, một số thay đổi có thời hạn restart và có thể bị áp dụng theo chính sách dịch vụ khi quá hạn; vì vậy không giả định có thể để restart pending vô thời hạn. Theo dõi cả các cảnh báo scheduled maintenance và đường liên hệ vận hành.

### 15.2. Ma trận xử lý sự cố

| Hiện tượng | Nguyên nhân cần kiểm tra | Hướng xử lý |
|---|---|---|
| Không thấy instance type mong muốn trong Console | Family không tương thích, zone thiếu capacity, billing restriction | Kiểm tra danh sách type hỗ trợ, zone, image, quota |
| Instance type đã đổi nhưng OS vẫn thấy CPU/RAM cũ | Thay đổi chưa có hiệu lực do chưa Restart ECS | Đọc trạng thái task, restart bằng Console/API đúng quy trình |
| ECS không Start sau Economical Stop | Capacity bị giải phóng, NoStock, quá hạn thanh toán | Xem lỗi API, cân nhắc type khác hoặc chờ availability theo kế hoạch |
| Public endpoint mất sau khi Start | Static public IP đổi sau Economical Stop | Kiểm tra IP mới, DNS/allowlist; cân nhắc EIP |
| ECS báo Running nhưng API 502/503 | Java service không start, readiness lỗi, dependency RDS/OSS | Kiểm tra systemd, log, ALB health, network và DB |
| ECS Stop bị kẹt ở Stopping | OS shutdown chậm, I/O, update hoặc lỗi kernel | Kiểm tra screenshot/console, logs, chờ hợp lý và chỉ Force khi bắt buộc |
| Sau đổi thế hệ, máy không boot hoặc disk không mount | Driver/NVMe device name, fstab hoặc OS không hỗ trợ | Dùng console cứu hộ, sửa định danh disk theo UUID, rollback có kiểm soát |
| Cloud disk đã tăng nhưng df -h không đổi | Partition/filesystem chưa được mở rộng | Kiểm tra lsblk, filesystem và quy trình mở rộng phù hợp |
| Truy cập SSH/RDP lỗi sau sửa mạng | SG, route, public IP, OS firewall, service chưa start | Kiểm tra lớp mạng đến OS; dùng đường quản trị dự phòng |
| Ứng dụng lỗi dữ liệu sau Force | Cache chưa flush, DB transaction hoặc filesystem bị lỗi | Khôi phục theo backup và kiểm tra integrity |
| Chi phí vẫn cao khi ECS Stopped | Standard Mode hoặc disk/EIP/snapshot còn phí | Xác minh stop mode và tách từng hạng mục billing |
| ECS đã Release nhưng còn hóa đơn | EIP, disk, snapshot và dịch vụ phụ trợ còn lại | Đối soát resource inventory với billing và retention |
| Auto Scaling tạo máy khác khi bảo trì | Instance bị đánh giá unhealthy hoặc ASG action | Phối hợp ASG lifecycle hook, instance protection và maintenance plan |

### 15.3. Phương pháp tìm nguyên nhân theo thứ tự

1. **Xác nhận instance ID, account và region**; tránh điều tra nhầm máy.
2. Xem **ECS status, task và system event** để biết đang ở bước nào.
3. Kiểm tra **OS boot, disk mount, network interface**.
4. Kiểm tra **systemd/process, log và readiness**.
5. Kiểm tra **ALB, RDS, OSS, queue và các dependency**.
6. So sánh **metric trước/sau** với giả thuyết ban đầu.
7. Chỉ rollback/Force/restore khi hiểu tác động dữ liệu và đã ghi nhận quyết định.

Ví dụ: nếu **HTTP 503** bắt đầu sau thay type, node đã Running nhưng Java không khởi động thì xử lý systemd/JVM trước. Nếu ECS không có public IP sau Economical Mode, đừng đổi RAM hoặc disk để chữa lỗi mạng.

## 16. Bài toán thực tế: nâng cấu hình shop-api từ 2 lên 4 vCPU

Một dịch vụ Spring Boot nhận khoảng 150 request/giây, chạy trên hai ECS sau ALB. Mỗi node dùng 2 vCPU/4 GiB RAM. CPU giờ cao điểm đạt 90%, p95 latency tăng, RDS còn dư capacity. Đội muốn thử type 4 vCPU/8 GiB.

### 16.1. Phương án được chọn

- Thay type từng ECS để giữ một backend còn phục vụ.
- Ưu tiên khởi động lại bằng phương thức ECS để cấu hình có hiệu lực.
- Giữ phiên ứng dụng ở store dùng chung, không phụ thuộc memory của node.
- Chạy smoke test một node trước khi nâng node thứ hai.
- Theo dõi số lượng backend healthy để tránh giảm tổng capacity dưới ngưỡng tối thiểu.
- Xác nhận nếu một backend còn lại không chịu đủ lưu lượng thì cần thêm node tạm hoặc giảm tải trước, không cứ thế dừng một nửa cụm.

~~~mermaid
flowchart TD
    METRIC["Đo CPU / p95 / 5xx trước thay đổi"] --> CHECK["Backup, kiểm tra quota, type và rollback"]
    CHECK --> A["Drain ECS-A khỏi ALB"]
    A --> AUP["Stop/Change Type/Start ECS-A"]
    AUP --> AHEALTH{"A healthy và metric ổn?"}
    AHEALTH -->|Không| ROLL["Giữ A ngoài traffic, sửa hoặc rollback"]
    AHEALTH -->|Có| BACK["Đưa ECS-A lại ALB"]
    BACK --> B["Drain và đổi cấu hình ECS-B"]
    B --> BHEALTH{"B healthy?"}
    BHEALTH -->|Không| ROLL
    BHEALTH -->|Có| MON["Theo dõi p95, CPU, lỗi, chi phí"]
~~~

**Kịch bản thất bại:** ECS-A sau đổi type báo Running nhưng JVM bị OOM vì JVM flags/heap không phù hợp hoặc driver IO không tương thích. Không lập tức dừng ECS-B. Giữ ECS-B phục vụ, xem log, sửa hoặc rollback ECS-A, chỉ tiếp tục khi có bằng chứng A ổn định.

### 16.2. Dùng dữ liệu để đánh giá kết quả

| Chỉ số | Trước (giả định) | Ngưỡng sau thay đổi (giả định) | Ý nghĩa |
|---|---|---|---|
| CPU cao điểm mỗi node | 90% | Dưới 70% trong cùng tải | Type mới có dư địa tính toán |
| p95 latency | 900 ms | Dưới 450 ms | Cải thiện trải nghiệm |
| HTTP 5xx | 0,8% | Dưới 0,2% | Chất lượng dịch vụ |
| Healthy backends | 2 | Không dưới mức đã phê duyệt trong bảo trì | Kiểm soát availability |
| Chi phí compute/ngày | Theo bill hiện tại | Trong budget đã duyệt | Đánh đổi hiệu năng/phí |

Đây là **dữ liệu giả định**, không phải benchmark Alibaba Cloud. Khi đánh giá thực tế, phải so sánh trong cùng tải/khung thời gian, xem khả năng database/network ảnh hưởng số liệu và ghi nhận phần tăng chi phí.

## 17. Bài thực hành sandbox: Stop, Start và thay cấu hình

**Điều kiện:** ECS pay-as-you-go trong tài khoản thử nghiệm, sử dụng VPC, cloud disk thông thường, không chứa dữ liệu thật, có budget, owner và quyền phù hợp. Nếu không có tài khoản thử nghiệm thì hoàn thành phần thiết kế, dự đoán và đối chiếu qua Console mô phỏng thay vì tạo nguồn lực có phí.

### Phần A — Kiểm kê ban đầu

1. Ghi region, zone, instance ID, type, billing method, RAM role, VPC, vSwitch, private IP, static public IP/EIP nếu có.
2. Ghi system/data disk ID, dung lượng, có hay không tùy chọn release-with-instance.
3. Trên Linux, ghi kết quả các lệnh chỉ đọc:

~~~bash
uname -a
lscpu
free -h
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINT,UUID
df -hT
ip -br addr
ip route
systemctl --failed
~~~

4. Nếu có ứng dụng mẫu, ghi HTTP health và process đang chạy.
5. Đặt tiêu chí phục hồi: instance Running, service tự start, dữ liệu mẫu còn đúng, IP/route phù hợp.

### Phần B — So sánh Stop Standard và Economical

1. Ghi dự đoán thành phần nào còn phí và địa chỉ nào được giữ trong hai mode.
2. Tạo **snapshot** theo chính sách lớp hoặc kiểm tra dữ liệu đã backup.
3. Thực hiện **Stop Standard** bằng Console, theo dõi trạng thái đến Stopped, thử truy cập HTTP và ghi nhận không còn phục vụ.
4. Start lại, kiểm tra OS, app health, IP và tình trạng disk.
5. Nếu type hỗ trợ và không có dữ liệu/phụ thuộc quan trọng, lặp thử bằng **Stop Economical**.
6. Quan sát khác biệt giữa private IP, static public IP và EIP, đồng thời ghi nhận phí disk/snapshot/EIP vẫn có thể chạy.
7. Nếu Start lỗi NoStock, ghi nguyên nhân và kế hoạch giải quyết, không dùng Force/release máy để sửa vô cớ.

### Phần C — Thay instance type trong phạm vi cho phép

1. Chọn target instance type tương thích trong Console, xem giá mới.
2. Đọc trước quy trình, tạo backup và chọn maintenance window.
3. Stop Standard khi cần, xác nhận Stopped, đổi type, Start lại.
4. So sánh lscpu/free -h và metric trước/sau; kiểm tra systemd, network, filesystem.
5. Ghi time window gián đoạn và tình huống nếu type cũ không còn có thể chọn khi muốn rollback.

**Không cần chứng minh bằng thao tác Force Stop**: chỉ phân tích rủi ro và mô phỏng trên giấy. Force không cung cấp giá trị học tập tương xứng với nguy cơ mất dữ liệu.

### Phần D — Thực hành lập kế hoạch resize disk

Nếu được cấp một cloud disk thử nghiệm đã backup, xem trước thao tác tăng dung lượng trong Console. Ghi nhận hai bước **ResizeDisk** và **Expand partition/filesystem**. Dùng lsblk/df -hT để chứng minh vì sao tăng dung lượng cloud disk chưa đồng nghĩa filesystem lớn hơn.

Chỉ thực hiện lệnh chỉnh phân vùng khi giảng viên đã xác nhận disk ID, filesystem, bản backup và phương án restore. Không định dạng lại một disk đang có dữ liệu chỉ để hoàn thành bài.

### Phần E — Thu hồi và đối soát

1. Dừng ứng dụng và bảo đảm dữ liệu thử nghiệm không cần giữ hoặc đã backup.
2. Kiểm tra resource phụ thuộc; release ECS theo đúng quyền và chính sách thử nghiệm.
3. Ghi những disk, snapshot, EIP, OSS object hoặc dịch vụ khác còn tồn tại.
4. Kiểm tra hóa đơn theo region/resource ID sau chu kỳ cập nhật billing.
5. Đánh dấu tài nguyên đã thu hồi và người chịu trách nhiệm cho những bản backup còn giữ.

**Tiêu chí đạt:** phân biệt Stop Standard/Economical/Release; giải thích tác động IP và tính phí; chứng minh instance type mới được OS nhận sau restart; ghi nhận downtime và app health; chỉ ra quy trình rollback; xác nhận disk và các khoản phí còn lại.

## 18. Câu hỏi tự kiểm tra

1. ECS Running và ứng dụng healthy khác nhau ở điểm nào?
2. Restart từ ECS Console/API khác reboot bên trong Linux như thế nào khi áp dụng instance type mới?
3. Tại sao đổi vCPU thường đồng thời thay RAM theo instance type?
4. Những điều kiện cần kiểm tra trước khi chuyển instance type khác family/architecture?
5. Tăng cloud disk từ 40 lên 80 GiB xong mà df -h vẫn cho 40 GiB, nguyên nhân là gì?
6. Vì sao snapshot cloud disk chưa chắc là backup ứng dụng/DB nhất quán?
7. Standard Stop giữ gì và tính phí như thế nào?
8. Economical Stop giải phóng tài nguyên gì? Vì sao ECS có thể Start lỗi NoStock?
9. Private IP, static public IP và EIP có thay đổi giống nhau khi Economical Stop không?
10. Vì sao phải drain node khỏi ALB trước khi Restart?
11. Nếu ECS chạy batch consumer, cần xử lý message đang làm dở và retry ra sao?
12. Force Stop nguy hiểm thế nào so với Normal Stop?
13. Release khác Stop ở tác động tới instance ID, system disk và chi phí?
14. Vì sao sau Release vẫn có thể phát sinh hóa đơn EIP/snapshot/data disk?
15. Nếu hai ECS cùng phục vụ API, tại sao cần nâng từng node và giữ capacity dự phòng?
16. Làm gì nếu type mới đã kích hoạt nhưng ứng dụng không healthy?
17. Tại sao hệ thống cần backup/rollback plan trước khi thay image/OS?
18. Có thể dùng Economical Stop cho production một node cần RTO vài phút không? Cần xem điều kiện nào?

**Gợi ý:** (1) trạng thái máy so với khả năng xử lý nghiệp vụ; (2) chỉ ECS reboot áp dụng một số thay đổi hạ tầng; (3) chọn một bộ thông số type; (4) zone, driver/NVMe, OS, license, quotas; (5) phân vùng/filesystem chưa mở rộng; (6) dữ liệu đang ghi có thể thiếu transaction consistency; (7) giữ compute và thường tiếp tục phí; (8) thu hồi compute và static public IP, Start phụ thuộc capacity; (9) private IP/EIP được giữ còn static public IP có thể đổi; (10) tránh cắt request; (11) checkpoint, idempotency và ack sau commit; (12) mất buffer và có thể lỗi filesystem; (13) release xóa tài nguyên theo lựa chọn; (14) vòng đời phí độc lập; (15) giữ dịch vụ còn phục vụ; (16) drain, log, rollback hoặc node thay thế; (17) replace system disk xóa dữ liệu cũ; (18) rủi ro NoStock/IP và cần phương án phục hồi đáp ứng RTO.

## 19. Tài liệu chính thức Alibaba Cloud

Các tài liệu dưới đây là tham khảo để xác minh chức năng, hạn chế và quy trình theo phiên bản Alibaba Cloud ECS. Điều kiện vùng, instance family, loại disk, billing và Console có thể thay đổi. Khi triển khai thật, xác nhận theo resource và ngày thao tác.

- [ECS configuration change overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-of-instance-configuration-changes): đổi instance type, băng thông, giới hạn và thời điểm hiệu lực.
- [Change the instance type of a pay-as-you-go ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-type-of-a-pay-as-you-go-instance): Stop Standard, thay type, khởi động lại.
- [Upgrade or downgrade a subscription ECS instance](https://www.alibabacloud.com/help/en/ecs/user-guide/change-the-instance-types-of-subscription-instances): thay type theo kỳ hạn, restart và khoản phí.
- [Stop an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/stop-an-instance): Normal/Force, Standard/Economical và tác động.
- [Economical mode](https://www.alibabacloud.com/help/en/ecs/user-guide/economical-mode): tài nguyên bị release, IP, phí và nguy cơ không Start lại.
- [Restart an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/restart-instances): restart thông thường và cưỡng bức, yêu cầu áp dụng cấu hình.
- [Release an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance): disk/EIP/snapshot, phí và release protection.
- [Resize a disk (Linux)](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-linux-cloud-disks) và [Resize a disk (Windows)](https://www.alibabacloud.com/help/en/ecs/user-guide/resize-windows-cloud-disks): tăng dung lượng disk và mở rộng filesystem.
- [Block storage performance](https://www.alibabacloud.com/help/en/ecs/user-guide/block-storage-performance): IOPS, throughput, giới hạn instance/disk.
- [Replace the operating system (system disk)](https://www.alibabacloud.com/help/en/ecs/user-guide/replace-the-operating-system-of-an-instance): mất dữ liệu system disk và khôi phục.
- [ECS system events](https://www.alibabacloud.com/help/en/ecs/user-guide/summary): sự kiện bảo trì và restart.
- [Reduce costs with scheduled startup and shutdown](https://www.alibabacloud.com/help/en/ecs/user-guide/use-the-scheduled-startup-or-shutdown-feature-to-reduce-costs): OOS và lịch Stop/Start.
- [Instance overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-52): trạng thái, thay cấu hình và vòng đời ECS.

Để vận hành an toàn, mỗi thay đổi ECS cần gắn với **mục tiêu đo được, người chịu trách nhiệm, phương án gián đoạn, backup, kiểm chứng ứng dụng và đối soát chi phí**. Stop, Restart và Release là ba thao tác có hậu quả khác nhau; hãy chọn chúng dựa trên yêu cầu về dữ liệu, tính sẵn sàng và khả năng khôi phục của workload.
