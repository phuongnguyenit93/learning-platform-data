# Server Migration Center và chuyển máy chủ lên ECS trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện, bảo mật, quan sát và kiểm soát chi phí. Khi hệ thống đang chạy trên máy vật lý, máy ảo VMware hoặc một cloud khác, việc chuyển lên **Elastic Compute Service (ECS)** thường là bước đầu để hiện đại hóa hạ tầng.

Ví dụ, doanh nghiệp có máy ảo Linux chạy Nginx và API Spring Boot, thư mục upload, lịch cron và một MySQL cục bộ. Yêu cầu của doanh nghiệp là chuyển ứng dụng lên Alibaba Cloud nhưng vẫn giữ quyền truy cập, dữ liệu, chứng chỉ TLS, kết nối thanh toán, tính toàn vẹn đơn hàng và có đường quay lại khi ECS mới không đạt SLO.

**Server Migration Center (SMC)** hỗ trợ chuyển máy chủ vật lý, máy ảo tại chỗ và máy chủ từ một số cloud khác sang các đích được hỗ trợ, trong đó có **ECS custom image** và **ECS instance**. SMC giúp di chuyển system/data disks, thực hiện full migration và, ở những kịch bản phù hợp, đồng bộ gia tăng để giảm lượng dữ liệu cần truyền khi cắt chuyển.

Mục tiêu bài học:

1. Phân biệt rehost/lift-and-shift với replatform, chuyển database riêng và containerization.
2. Kiểm kê máy nguồn, dependency, OS, partition, network, dữ liệu và license.
3. Hiểu hai đích **ECS Image** và **ECS Instance**, đặc biệt rủi ro ghi đè dữ liệu đích.
4. Nhập migration source bằng SMC client, CLI activation command hoặc phương thức console được hỗ trợ.
5. Chạy migration test, full/incremental sync, final cutover, xác minh và rollback.
6. Bảo vệ tính nhất quán dữ liệu, quyền RAM, snapshot/image, backup và kiểm soát chi phí.

**Giới hạn trách nhiệm:** SMC chuyển dữ liệu ở cấp máy chủ; nó không tự chuyển topology mạng, kiểm tra tính nhất quán giao dịch của mọi database, chuyển license phần mềm, sửa hard-coded IP hay xác nhận nghiệp vụ đã chạy đúng sau khi chuyển. Các bước đó thuộc kế hoạch migration tổng thể.

## 2. Chọn chiến lược chuyển hệ thống phù hợp

### 2.1. Rehost/lift-and-shift

**Lift-and-shift** là di chuyển một máy hoặc workload tương đối nguyên trạng sang hạ tầng cloud. Với SMC, máy nguồn có thể được chuyển thành custom image rồi dùng image đó khởi tạo ECS, hoặc chuyển trực tiếp tới một ECS có sẵn trong điều kiện phù hợp.

Ưu điểm: giảm lượng thay đổi code trước migration, dễ đối chiếu cấu hình nguồn/đích, có thể lên kế hoạch theo nhiều wave và giữ phần lớn quy trình quản trị quen thuộc.

Đánh đổi: OS, driver, cấu hình bảo mật, cấu trúc disk, scripts cũ và technical debt vẫn tồn tại. Một ECS được tạo từ VM cũ **không tự có tính sẵn sàng cao**, auto scaling, backup/PITR, bảo mật ứng dụng hoặc chi phí tối ưu.

### 2.2. Đừng dùng SMC để thay mọi giải pháp dữ liệu

| Nhu cầu | Giải pháp nên cân nhắc | Giải thích |
| --- | --- | --- |
| Di chuyển hệ điều hành, ứng dụng và đĩa | SMC → ECS Image/Instance | Di chuyển cấp server |
| Chỉ chuyển MySQL/PostgreSQL với yêu cầu về transaction | **Data Transmission Service (DTS)** hoặc DB-aware tools | Chuyển schema/data/log với điều kiện hỗ trợ |
| Khôi phục RDS theo thời điểm | RDS backup/PITR hoặc dịch vụ backup được hỗ trợ | Khôi phục dữ liệu theo retention |
| Chuyển tệp người dùng sang object storage | OSS sync/migration theo nhu cầu | Tách dữ liệu ứng dụng khỏi VM |
| Chuyển app sang container | Replatform/ACK/ACR | Thay đổi packaging/deployment |
| Thay monolith bằng managed services | Refactor/modernization | Cần đánh giá kiến trúc và dữ liệu |

Tài liệu Alibaba Cloud SMC khuyến nghị sử dụng **DTS nếu chỉ cần migrate database**. Khi MySQL đang ghi liên tục trên một VM, việc copy disk không mặc định bảo đảm backup transaction-consistent; phải thiết kế điểm quiesce hoặc đồng bộ dữ liệu bằng công cụ phù hợp.

### 2.3. Bảng quyết định

| Hệ thống nguồn | Mục tiêu | Hướng đề xuất |
| --- | --- | --- |
| Linux VM chạy web tĩnh | Downtime chấp nhận được, ít thay đổi dữ liệu | SMC → custom image → ECS → smoke test |
| API giao dịch với MySQL cùng host | RPO rất thấp, downtime ngắn | SMC cho OS/app; database có phương án replication/DTS hoặc quiesce riêng |
| Windows VM với license gắn hardware | Cần giữ phần mềm chạy sau khi thay hardware | Đánh giá license, OS/region SMC support trước |
| Nhiều VM web/app/worker/DB | Phụ thuộc chéo, cần chuyển nhiều wave | Dependency map + điều phối dịch vụ/data |
| VM đã lỗi thời, app có thể đóng gói | Muốn giảm vận hành OS lâu dài | Cân nhắc replatform song song hoặc sau migration |

**Quy tắc:** chiến lược phụ thuộc SLO, RPO, RTO, dữ liệu và trạng thái ứng dụng, không chỉ phụ thuộc dịch vụ chuyển máy có khả dụng.

## 3. Kiến trúc và nguyên lý hoạt động của SMC

SMC có **client** chạy trên source để nhận diện và chuyển dữ liệu, cùng **console/control plane** để quản lý migration source, migration task và kết quả.

~~~mermaid
flowchart TD
    A["Source server: physical / VM / other cloud"] --> B["SMC client hoặc import có hỗ trợ"]
    B --> C["Migration source trong SMC console"]
    C --> D["Migration preflight / test"]
    D --> E["Full migration"]
    E --> F["Optional incremental sync"]
    F --> G{"Destination Type"}
    G -->|ECS Image| H["Custom ECS image"]
    H --> I["Tạo ECS mới từ image"]
    G -->|ECS Instance| J["Chuyển vào ECS đích tương thích"]
    I --> K["Verify app và dữ liệu"]
    J --> K
    K --> L["Cutover và monitoring"]
~~~

Theo tài liệu chính thức, trong nhiều kịch bản SMC sử dụng **intermediate ECS/disk tạm**, nhận dữ liệu từ source, tạo snapshots và image. Khi chọn destination instance, chính instance đó có thể được dùng như trung gian và hệ thống disk của đích bị thay đổi theo quy trình.

### 3.1. Hai lựa chọn đích

| Thuộc tính | ECS Image | ECS Instance |
| --- | --- | --- |
| Kết quả | Custom image, tạo ECS mới sau đó | Ghi máy nguồn vào ECS đã tồn tại |
| Cần chuẩn bị ECS đích trước? | Không bắt buộc | Có |
| Khả năng kiểm thử trước cutover | Tạo ECS thử trong mạng cô lập | Có thể ảnh hưởng instance đích |
| Rủi ro với dữ liệu có sẵn tại đích | Không ghi đè vào ECS sản xuất hiện hữu | **Dữ liệu ECS đích bị xóa/ghi đè** |
| Ràng buộc cấu hình | Tạo ECS dựa trên image và cấu hình tương thích | OS/disk của source và destination phải tương thích |
| Gợi ý | **Ưu tiên lab và đa số migration cần rehearsal** | Chỉ dùng sau review và backup đầy đủ |

**Cảnh báo:** tài liệu Alibaba Cloud nêu rằng migration đến một **ECS destination instance** sẽ xóa dữ liệu hiện có trên instance đó. Không chọn máy đích có dữ liệu quan trọng. Trong migration test theo kiểu instance, máy có thể không khả dụng và dữ liệu ghi trong cửa sổ test có thể bị mất khi rollback snapshot.

### 3.2. Full, incremental và final synchronization

**Full migration** truyền tập dữ liệu ban đầu. **Incremental migration** truyền các thay đổi phát sinh sau đó qua những đợt sync; đợt cuối nên được thực hiện khi workload đã tạm dừng ghi theo kế hoạch.

~~~mermaid
sequenceDiagram
    participant U as Users
    participant S as Source VM
    participant M as SMC
    participant D as ECS image/target
    U->>S: Đọc và ghi bình thường
    S->>M: Full copy
    M->>D: Truyền dữ liệu nguồn
    U->>S: Tiếp tục có thay đổi
    S->>M: Incremental copy
    M->>D: Đồng bộ các thay đổi
    Note over U,D: Cửa sổ cutover được phê duyệt
    U-->>S: Ngừng request ghi mới
    S->>M: Final incremental sau quiesce
    M->>D: Image/dữ liệu cuối
    D->>D: Boot và verify
    U->>D: Chuyển traffic
~~~

**SMC có thể thực hiện giai đoạn copy khi source đang chạy**, nhưng không đồng nghĩa mọi ứng dụng có thể chuyển cuối mà **không downtime**. Cửa sổ quiesce/final sync/boot/verify/DNS cần được tính vào RTO thực tế.

### 3.3. Các giới hạn trách nhiệm của công cụ

- SMC không tự tạo kiến trúc HA đa zone hoặc tự cân bằng tải.
- SMC không bảo đảm data consistency với transaction của database chạy đồng thời.
- SMC không tự sửa VPC route, security group, DNS, TLS hoặc IP allowlist của đối tác.
- SMC không tự giải quyết license gắn phần cứng, kernel/driver đặc thù hoặc software EOL.
- SMC không tự chuyển hệ thống thành cloud-native, container hóa hoặc giảm technical debt.
- SMC không chứng minh backup và rollback đã hoạt động nếu chưa diễn tập.

## 4. Inventory nguồn: chuẩn bị trước khi import

Đội vận hành cần tạo **migration inventory** và xác định dependency, vì di chuyển server là thay đổi vị trí triển khai của nhiều thành phần.

### 4.1. Các trường cần ghi

| Nhóm | Dữ liệu cần thu |
| --- | --- |
| Định danh | Hostname, owner, application ID, environment, business criticality |
| Loại source | Physical, VMware/Hyper-V/KVM, server nhà cung cấp khác |
| OS | Linux/Windows version, kernel, architecture x86/ARM, boot mode, EOL |
| Compute | vCPU, memory, CPU usage, peak load, GPU hoặc driver đặc biệt |
| Disks | System/data disks, allocated/used bytes, partitions, mountpoints, LVM, filesystem |
| Network | Private/public IP, NIC, route, firewall, DNS, proxy, ports và allowlist |
| Application | Nginx/IIS, JDK/runtime, services, cron, Windows Service, config |
| Database/data | Engine, version, transaction rate, upload directories, backup và logs |
| Dependencies | Payment, email, identity, DB, shared filesystem, APIs, queue |
| Security | Secrets, keys, certificates, OS users, EDR, disk encryption |
| Operations | RPO/RTO, monitoring, on-call, maintenance window, recovery runbook |
| Cost | Data transfer, cloud disks, VM bill, licensing, replication overhead |

### 4.2. Hệ điều hành và disk có thể gây lỗi

Máy nguồn boot được trên hypervisor cũ chưa chắc chạy được trên ECS. Những ràng buộc thường gặp:

1. Bootloader/kernel không tương thích thiết bị ảo hóa đích.
2. Network interface được cấu hình theo MAC address hoặc device name cũ.
3. Partition EFI/BIOS, LVM, RAID, encrypted disk, filesystem đặc biệt.
4. Driver, kernel modules hoặc vendor guest tools không còn phù hợp.
5. OS, CPU architecture hoặc license không được hỗ trợ tại region đã chọn.
6. Dung lượng disk đích không đủ cho cấu trúc partition, dù lượng dữ liệu thực tế thấp.
7. Có data disk chưa mount, mount động hoặc folder nằm ngoài phạm vi copy.

Theo hướng dẫn SMC, **data disks không có mount target có thể không được migrate theo mặc định**. Trước khi bắt đầu, phải đối chiếu tất cả disk/mountpoint và cấu hình điều chỉnh partition được hỗ trợ.

### 4.3. Tách dữ liệu sống và dữ liệu tái tạo được

Ví dụ trên Linux:

~~~text
/                   OS and application dependencies
/opt/shop-api       Binary, configuration, scripts
/var/lib/mysql      Database files thay đổi liên tục
/srv/uploads        Files do khách hàng upload
/var/log            Logs
/tmp                Temporary files
~~~

Đặt câu hỏi: Có cần di chuyển toàn bộ log? File tạm có thể bỏ? MySQL cần backup/dữ liệu log ở mốc nào? Uploads có tiếp tục được ghi khi full copy? Thư mục có mount bên ngoài không?

Đối với dữ liệu động quan trọng, cần **backup có hiểu database** và cơ chế chốt ghi cuối. Không hash trực tiếp các file database đang ghi rồi kỳ vọng khớp tuyệt đối.

### 4.4. Dependency map và thứ tự chuyển

~~~mermaid
flowchart TD
    W["Nginx / Web"] --> A["Spring Boot API"]
    A --> DB["MySQL / Database"]
    A --> F["Upload directory / OSS"]
    A --> P["Payment & email providers"]
    A --> Q["Queue / background workers"]
    M["Monitoring / backup / identity"] -.-> A
    M -.-> DB
~~~

Đối với nhiều VM, có thể phải chuyển database hoặc thiết lập kết nối hybrid trước rồi mới chuyển application. **Không có một thứ tự wave cố định** cho mọi hệ thống; thứ tự phải dựa trên luồng dữ liệu và điều kiện nguồn sự thật.

## 5. Thiết kế ECS và mạng đích

### 5.1. Kiến trúc tham chiếu

~~~mermaid
flowchart TD
    U["Users"] --> DNS["DNS / optional WAF"]
    DNS --> ALB["ALB / public entry"]
    subgraph V["Alibaba Cloud VPC"]
        ALB --> ECS["ECS migrated application"]
        ECS --> RDS["Private RDS / database"]
        ECS --> OSS["OSS / file storage"]
        ECS --> MON["CloudMonitor / SLS"]
    end
    OPS["Bastion / VPN / approved management"] --> ECS
~~~

SMC di chuyển một máy, còn kiến trúc đích vẫn cần **VPC, vSwitch, security group, route, load balancer, DNS, TLS, IAM, monitoring và backup**. Nếu ứng dụng phục vụ Internet, nên tách đường truy cập người dùng khỏi cổng quản trị, dùng ALB/WAF theo nhu cầu. Không tự mở SSH/RDP cho mọi IP.

### 5.2. Chọn region, zone và ECS class

1. Chọn region phù hợp yêu cầu data residency, latency và các dịch vụ phụ thuộc.
2. Chọn zone có ECS instance type và disk category phù hợp.
3. Đo CPU/memory peak, disk IOPS và network throughput từ source để right-size.
4. Kiểm tra OS architecture và khả năng khởi tạo image trên instance class dự kiến.
5. Kiểm tra quota và khả năng tạo **intermediate/target instances, disks, snapshots, images**.
6. Chọn VPC/subnet sao cho có đủ IP và đường private tới database, OSS endpoints hoặc các dịch vụ cần.
7. Lập phương án HA nhiều ECS/multi-zone nếu mục tiêu RTO/availability đòi hỏi.

Một VM được nâng lên ECS mạnh hơn không tự khắc phục ứng dụng nghẽn database hoặc phụ thuộc dịch vụ ở máy nguồn.

### 5.3. Security group và mạng

| Nguồn | Đích | Port ví dụ | Chính sách |
| --- | --- | --- | --- |
| ALB | ECS Spring Boot | TCP 8080 | Chỉ cho phép entrypoint được duyệt |
| ECS | RDS MySQL | TCP 3306 | Private path, whitelist/SG phù hợp |
| ECS | OSS | HTTPS 443 | RAM Role và kết nối theo môi trường |
| Bastion/VPN | ECS | SSH 22 / RDP 3389 | Chỉ nguồn quản trị tin cậy |
| Monitoring | ECS agent/exporter | Theo agent | Tối thiểu cần thiết |
| SMC client nguồn | SMC endpoints/intermediate | Theo tài liệu SMC | Chỉ trong giai đoạn migration |

Theo mô tả kỹ thuật SMC, quá trình truyền dữ liệu qua intermediate instance trong một số kịch bản dùng các cổng **8080 và 8703**. Đây **không phải hướng dẫn mở cổng toàn Internet vô điều kiện**. Phải kiểm tra endpoint và rules cho **phương thức đang dùng**, chỉ cho phép nguồn phù hợp và thu hồi sau hoàn tất.

### 5.4. Public và private migration

Nếu source có egress Internet:

- Kiểm tra DNS, proxy, TLS, firewall và băng thông tới endpoints của SMC.
- Bảo vệ activation code và thông tin truy cập.
- Tránh chạy lệnh import từ URL không đáng tin.

Nếu source không ra Internet hoặc có yêu cầu dữ liệu riêng, khảo sát **private network migration** được Alibaba Cloud hỗ trợ, kết nối VPC, băng thông và route. Không tạo IP public cho RDS hoặc nới firewall rộng chỉ để thử chuyển máy.

## 6. RAM, bảo mật và bảo vệ dữ liệu

### 6.1. Phân tách vai trò

| Vai trò | Trách nhiệm |
| --- | --- |
| Migration planner | Inventory, RPO/RTO, dependency map, lịch và tiêu chí |
| Source admin | Quản lý OS và SMC client trên máy nguồn |
| SMC operator | Tạo migration source/task, theo dõi tiến trình |
| ECS/network admin | Chuẩn bị ECS, VPC, vSwitch, SG, IAM, snapshots |
| DB/app owner | Quiesce, consistency, xác minh giao dịch và API |
| Change approver | Phê duyệt downtime, ghi đè dữ liệu đích, rollback |
| Security/auditor | Review log, image/snapshot rights, secrets và license |

Sử dụng **RAM permissions tối thiểu** thay vì AccessKey của tài khoản chủ. Activation code phục vụ import cũng cần giới hạn quyền chia sẻ, thời gian hiệu lực và phạm vi.

### 6.2. Trước migration

- Backup OS/data và kiểm tra phục hồi bằng bài thử được phép.
- Kiểm kê private keys, TLS certificates, passwords, secrets, license files.
- Xác minh đường truyền, encryption và quyền đọc host của SMC client.
- Đảm bảo máy nguồn không bị chiếm quyền hoặc chứa malware trước khi đưa image lên cloud.
- Ghi change ticket và người phê duyệt.
- Bảo vệ data dump hoặc snapshots khỏi truy cập ngoài phạm vi.

### 6.3. Sau migration

- Xác nhận SG và firewall host không phơi cổng quản trị.
- Review local users, SSH keys, RDP, certificates và credentials có thể cần rotate.
- Xác nhận package/runtime không EOL và có lịch patching.
- Dùng **ECS RAM Role** khi ứng dụng cần truy cập OSS hoặc Alibaba Cloud APIs.
- Bật giám sát, audit, backup và kế hoạch DR.
- Không để cả source và ECS đích cùng chạy worker/cron/payment jobs khi chỉ có một writer hợp lệ.

**Custom image/snapshot là bản sao của máy nguồn và có thể chứa secrets**, nên phải quản lý quyền share/copy/delete chặt chẽ, kể cả khi môi trường đích chỉ là lab.

## 7. Bước 1 — Nhập migration source vào SMC

### 7.1. Chuẩn bị trước thao tác

Hoàn thành các điều kiện:

- Tài khoản Alibaba Cloud được phép dùng SMC/ECS/snapshot và billing.
- Source OS/version/architecture nằm trong phạm vi hỗ trợ.
- Có kết nối source tới SMC endpoints hoặc phương án private migration.
- Inventory disk/partitions/mountpoints chính xác.
- Đã chọn region, target type và có quyền RAM.
- Đã có backup và người duyệt thay đổi.

### 7.2. Các phương thức import

Theo tài liệu SMC, có thể nhập nguồn bằng:

1. **CLI command generated by console:** SMC console sinh activation command. Operator đăng nhập máy nguồn và chạy với quyền OS phù hợp.
2. **SMC client:** tải bản client đúng Linux/Windows/architecture, kích hoạt bằng mã hoặc credential hợp lệ theo hướng dẫn.
3. **Console import:** khả dụng cho một số loại nguồn/kịch bản theo tính năng cloud và agent.
4. **Agentless VMware:** kịch bản riêng sử dụng Server Migration Connector/vCenter, không bắt buộc cài client trên từng guest VM nếu sản phẩm hỗ trợ.

Không tự tạo lệnh shell giả định có token thật; activation command phải lấy từ **console chính thức**, đọc trước khi chạy và không chép vào Git/tài liệu công khai.

### 7.3. Quy trình console chung

1. Đăng nhập **Server Migration Center** bằng account/RAM identity phù hợp.
2. Mở **Migrate to Cloud → Server Migration** hoặc menu tương ứng của giao diện đang dùng.
3. Chọn **Import Source Servers**.
4. Chọn loại nguồn: physical/VM/other cloud hoặc loại được hỗ trợ.
5. Chọn phương thức import; nếu dùng CLI, **Generate activation code**.
6. Trên source được phép, chạy command do console cung cấp bằng quyền hệ điều hành phù hợp.
7. Kiểm tra trên SMC console trạng thái source đã **online**.
8. Ghi source ID và đối chiếu OS, disk, size, mountpoints.

### 7.4. Kiểm tra sau import

| Thông tin | Điều cần xác nhận |
| --- | --- |
| Source ID/hostname | Đúng máy nguồn dự kiến |
| Operating system | Đúng version/architecture |
| Source status | Client online, không mất kết nối |
| System disk | Dung lượng/partition đúng |
| Data disks | Không thiếu disk có mountpoint |
| Network | Đường truyền ổn định |
| Workgroup/wave | Đúng nhóm và owner |
| Client logs | Không có lỗi nghiêm trọng |

Nếu thất bại, kiểm tra log client, activation code, OS permission, firewall, egress, proxy, TLS, DNS và giới hạn sản phẩm. Theo hướng dẫn SMC, thư mục log/client thường có thể ở **/smc** trên Linux hoặc **C:\smc** trên Windows tùy cách import; không giả định đây là đường dẫn phổ quát cho mọi phiên bản.

## 8. Bước 2 — Tạo task, chọn đích và chạy migration test

### 8.1. Các tham số task

Trong SMC console, chọn migration source, rồi **Start Migration**. Review các tham số được hiển thị:

- **Destination Type:** ECS Image hoặc ECS Instance.
- **Destination Region:** vùng hợp lệ có đủ resource.
- **Image name** hoặc **destination ECS ID** chính xác.
- **Disk/partition layout:** system disk, data disk, mountpoints, LVM, kích thước.
- **Data transmission:** bandwidth/transfer throttle, compression, checksum options khi hỗ trợ.
- **Execution method:** migration test chỉ kiểm tra hoặc test rồi tự migrate.
- **Incremental synchronization:** có cần đồng bộ nhiều đợt trước cutover hay không.
- **Cost/impact warnings:** máy đích, snapshot và intermediate resources.

Không chỉ dựa trên dung lượng data đã dùng để chọn kích thước disk đích: cấu trúc partition và giới hạn của OS/SMC vẫn quan trọng.

### 8.2. Migration test/drill

Tài liệu **Configure a migration test** của Alibaba Cloud cập nhật tháng 10/2026 mô tả khả năng thử migration cho một số kịch bản **Linux server → ECS image/instance**.

Các lựa chọn:

- **Test Only:** chỉ chạy đánh giá; người vận hành phải tự quyết định và khởi động migration thật.
- **Test and Migrate:** có thể tự khởi động migration khi các kiểm tra đáp ứng điều kiện.

**Cảnh báo:** Test với destination ECS instance có thể tạo snapshots, khiến máy đích **tạm không khả dụng** và làm mất dữ liệu ghi vào đó trong thời gian test nếu bị rollback. Không dùng production ECS có dữ liệu quan trọng làm máy thử.

### 8.3. Kiểm tra kết quả test

| Nhóm lỗi | Dấu hiệu | Giải pháp |
| --- | --- | --- |
| OS/boot | Không đạt compatibility check | Xác minh kernel, bootloader, driver và support list |
| Disk | Lỗi partition/size | Review mount/LVM/filesystem/dung lượng |
| Network | Client offline hoặc transfer failure | DNS, egress, proxy, firewall, bandwidth |
| IAM | Forbidden/unauthorized | RAM permissions, identity và resource scope |
| Quota | Không tạo intermediate/target | Kiểm tra ECS class, region, snapshot/disk quota |
| License | OS/app không kích hoạt | Kiểm tra điều kiện license và vendor |
| Data | App/DB nhất quán chưa rõ | Lập final sync và DB-aware backup |

Không bỏ qua **Critical findings** chỉ để đạt ngày migration. Khi tính năng test không hỗ trợ OS/kịch bản, phải thay bằng rehearsal thích hợp và ghi rõ phần chưa kiểm chứng.

## 9. Bước 3 — Full migration và incremental migration

### 9.1. Full data transfer

Khi full migration chạy:

1. Theo dõi trạng thái SMC task và source online.
2. Đo CPU, memory, disk I/O, network trên source.
3. Ghi throughput, duration và errors để cập nhật ETA.
4. Không dừng/khởi động lại hoặc xóa intermediate instance.
5. Không thay đổi đột ngột partition hoặc tắt client đang truyền dữ liệu.
6. Theo dõi data disk và log lỗi để phát hiện phần bị bỏ sót.

Sao chép nền có thể làm tăng tải source; nếu ứng dụng gần bão hòa CPU/disk, cần giới hạn bandwidth hoặc chuyển sang cửa sổ thấp tải. Tốc độ truyền phụ thuộc nhiều yếu tố ngoài cấu hình task.

### 9.2. Incremental synchronization

Tài liệu **Incremental server migration** cập nhật 2026 mô tả việc đồng bộ thay đổi sau full migration, với interval cấu hình theo tính năng. Trong kịch bản được tài liệu trình bày:

- Automatic sync interval có thể từ **1 giờ đến 7 ngày**.
- Mỗi lần incremental có thể sinh một ECS custom image hoàn chỉnh, phản ánh trạng thái dữ liệu sau đồng bộ.
- Số images giữ lại và chính sách dọn ảnh hưởng chi phí.
- Mỗi đợt gồm **comparison phase** (phụ thuộc data size/disk I/O) và truyền phần thay đổi (phụ thuộc network).

Đây là điều kiện của tính năng trong tài liệu, không bảo đảm mọi migration type/region có cùng parameter. Kiểm tra option trên SMC console hiện hành.

### 9.3. Final sync

Để tránh mất dữ liệu khi cutover:

1. Thông báo maintenance window.
2. Chặn request **ghi mới** vào source, drain các request đang xử lý.
3. Tạm dừng cron, queue consumers, event workers và tác vụ có side effect.
4. Với DB chạy trên source, dùng cách quiesce/flush/checkpoint phù hợp engine.
5. Ghi mốc UTC và last committed transaction/event checkpoint.
6. Chạy incremental cuối khi hệ thống nguồn đã có trạng thái nhất quán.
7. Đợi complete; kiểm tra image/data và kết quả task.
8. Chọn **Complete Incremental Synchronization** khi được phê duyệt.
9. Không tự bật lại nguồn như writer sau khi đích đã nhận ghi.

Theo hướng dẫn SMC, sau khi **Complete Incremental Synchronization** thì job được **finalize** và không thể chạy đồng bộ thêm trên job đó. Nếu cần cập nhật tiếp có thể phải tạo migration job mới. Không hoàn tất quá sớm.

### 9.4. Ước lượng băng thông và downtime

~~~text
transfer_seconds ~= bytes_to_transfer * 8 / effective_bits_per_second

total_migration =
    comparison_time
  + transfer_time
  + snapshot_image_creation
  + checks_and_validation

cutover_downtime =
    stop_new_writes
  + final_incremental
  + ECS_boot_and_configuration
  + application_validation
  + traffic_switch
~~~

Ví dụ **200 GiB** dữ liệu và uplink hiệu dụng **200 Mbit/s**:

~~~text
200 GiB = 200 * 1,073,741,824 bytes
Bits    = 200 * 1,073,741,824 * 8 = 1.718 * 10^12 bits
Time    = 1.718 * 10^12 / 200,000,000 = 8,590 seconds
        = khoảng 2,4 giờ chỉ cho transfer lý thuyết
~~~

Chưa cộng disk comparison, I/O, packet overhead, compression, retransmissions, image creation hoặc kiểm thử. Thực tế cần dùng **migration test** và **đo transfer speed** thay vì cam kết cứng theo công thức.

## 10. Đảm bảo nhất quán dữ liệu và nghiệp vụ

### 10.1. Trường hợp database chạy trên VM

Nếu MySQL đang ghi khi SMC copy đĩa, data files và transaction logs có thể được lấy ở các thời điểm khác nhau. Việc VM đích boot và MySQL tự chạy crash recovery không chứng minh mọi transaction nghiệp vụ đã được giữ đầy đủ.

Quy trình nên có:

- Xác định DB engine và transaction/backup/log semantics.
- Thiết kế **quiesce** ứng dụng và database trước lần final sync.
- Hoặc dùng **DTS/native replication/backup có hiểu database** để chuyển dữ liệu ở mức transaction.
- Kiểm tra schema, row counts, constraints, transaction IDs và dữ liệu ghi sau mốc backup.
- Có kế hoạch đối soát với payment provider, queue, email và OSS.
- Chỉ xác định **một writer hợp lệ** sau cutover.

### 10.2. Tách app VM khỏi database

~~~mermaid
flowchart LR
    OLD["VM cũ: Nginx + Spring Boot"] --> ODB["MySQL cũ"]
    NEW["ECS: Nginx + Spring Boot"] --> RDS["Alibaba Cloud RDS"]
    OLD -. "SMC rehost" .-> NEW
    ODB -. "DTS hoặc DB-aware sync" .-> RDS
~~~

Khi chuyển DB riêng, phải kiểm tra engine/version, charset, collation, time zone, migration scripts, users/privileges, application connection pool, TLS và network path. Trong lúc dual-running, ứng dụng không được tự ghi vào hai DB độc lập nếu chưa có giải pháp đồng bộ/consistency được chứng minh.

### 10.3. External side effects

| Thành phần | Rủi ro khi hai môi trường cùng chạy | Biện pháp |
| --- | --- | --- |
| Cron job | Job chạy hai lần | Single active scheduler, idempotency |
| Message consumer | Xử lý trùng sự kiện | Event ID, deduplication, checkpoint |
| Payment | Thu tiền hai lần | Provider transaction ID, idempotency, reconciliation |
| Email | Gửi hai email xác nhận | Outbox và send log |
| Upload | File mới vẫn được ghi vào VM cũ | Stop writes/cutover upload endpoint |
| License | VM đích không kích hoạt được | Kiểm tra với vendor trước |

Nếu source được giữ để rollback, nên chặn các tác vụ gây side effect khi ECS đã phục vụ. Rollback phải tính đến dữ liệu phát sinh ở đích, không chỉ đảo DNS.

## 11. Kiểm chứng ECS và ứng dụng sau migration

### 11.1. Kiểm tra hệ điều hành

Khi tạo ECS từ custom image hoặc hoàn tất direct migration:

1. Xác minh trạng thái ECS, boot console và kết nối quản trị.
2. Xác minh kernel, disk mounts, filesystem, disk usage và phân vùng.
3. Kiểm tra network interface/IP/route/DNS resolver.
4. Kiểm tra service startup, timezone, NTP và OS logs.
5. Xác nhận license và các agent/driver tương thích.
6. Đảm bảo firewall/SELinux/Windows security không bị hạ cấp ngoài chủ đích.

Các lệnh Linux **chỉ đọc**, chạy trên máy lab được phép:

~~~bash
uname -a
lsblk -f
df -hT
ip addr show
ip route show
systemctl --failed
journalctl -b -p warning --no-pager
~~~

Không phải mọi distribution có systemd; chọn lệnh tương ứng. Không tự chỉnh bootloader/network production nếu chưa có backup.

### 11.2. Kiểm tra application

Ví dụ Spring Boot có Actuator được cấu hình phù hợp:

~~~bash
# Tên service/endpoint chỉ là minh họa.
systemctl status shop-api --no-pager
curl --fail --silent --show-error http://127.0.0.1:8080/actuator/health
~~~

Lệnh thành công chỉ chứng minh một phần hệ thống. Kiểm tra tiếp:

- Đăng nhập, session/token/cookie và quyền người dùng.
- Đọc sản phẩm, tạo giao dịch test có thể đảo ngược.
- Kết nối database, timeout, TLS, pooling và truy vấn quan trọng.
- Đọc/ghi uploads/OSS, shared drives và external APIs.
- Email, queue/event consumer và scheduled jobs.
- Tải thử, p95 latency, error rate, CPU, disk IOPS.
- HTTPS/TLS certificates, host header và callback allowlist.

### 11.3. Đối chiếu dữ liệu trước và sau

| Thành phần | Đo ở nguồn | Đo ở ECS | Điều kiện |
| --- | --- | --- | --- |
| OS/disk mounts | Danh sách mountpoint | Mountpoint tương ứng | Không thiếu volume |
| Static files | Hash/size | Hash/size | Khớp tập đã chốt |
| Configs | Phiên bản cấu hình | Phiên bản được phép | Không còn IP/secrets sai |
| Database | Committed checkpoint/record counts | Checkpoint/records | Nhất quán theo policy |
| Uploads | Object/file list tại mốc chốt | Object/file list | Không thiếu file |
| Background jobs | Checkpoint/active owner | Checkpoint/active owner | Không xử lý trùng |
| Business metrics | SLO baseline | SLO sau cutover | Trong ngưỡng cho phép |

**Không dùng hash file database đang ghi** làm chứng cứ consistency duy nhất. Dữ liệu động cần checkpoint và kiểm tra nghiệp vụ.

### 11.4. Kiểm tra mạng sau khi đổi máy

SMC lưu ý địa chỉ IP có thể thay đổi. Cần xem:

- DNS A/CNAME và TTL, ALB backend/target group.
- Security group, WAF, inbound/outbound firewall, NAT gateway.
- TLS certificate, SNI, hostname, reverse proxy.
- IP allowlist bên đối tác hoặc payment/email provider.
- Database private endpoint và route qua VPN/Express Connect/CEN nếu có.
- Monitoring agent, backup, OS management, CMDB.
- Quy định domain/ICP filing nếu vùng và trường hợp thực tế áp dụng.

Đổi DNS không đồng nghĩa mọi client chuyển ngay vì còn DNS cache và kết nối dài. Cần theo dõi traffic thực tới hai môi trường.

## 12. Cutover có kiểm soát

### 12.1. Go/No-Go

| Điều kiện | Go | No-Go |
| --- | --- | --- |
| Backup | Có bản backup và đã thử restore | Không có đường phục hồi |
| SMC | Full/final sync hoàn tất và có kết quả | Client mất kết nối, sync error |
| ECS | Boot, disk, app, network đạt | Máy đích không vào được |
| Database | Checkpoint và business checks đạt | Mất/trùng transaction chưa xử lý |
| Dependency | Payment, SMTP, queue, OSS đúng | Lỗi tích hợp quan trọng |
| Capacity | ECS/DB/network đạt tải dự kiến | SLO không đạt |
| Security | SG, IAM, TLS, secrets và logging được review | Public exposure/secret issue |
| Operations | Có owner, incident channel, rollback plan | Không có người quyết định |

Trạng thái SMC **Completed** chưa đủ để Go. Quyết định phải dựa trên kết quả **end-to-end**.

### 12.2. Timeline ví dụ

~~~text
T-7 ngày   Inventory, backup test, compatibility check
T-3 ngày   Full migration và boot ECS từ test image
T-1 ngày   Incremental sync, rehearsal, change freeze
T-60 phút  Go/No-Go, baseline SLO, thông báo maintenance
T0         Dừng ghi mới trên source, drain inflight requests
T+10 phút  Stop cron/worker, final incremental, chốt checkpoint
T+25 phút  Boot/configure ECS, database and business checks
T+40 phút  DNS/ALB traffic switch
T+55 phút  Synthetic tests và monitoring
T+90 phút  Đánh giá đóng maintenance sau phê duyệt
~~~

Mốc này chỉ là ví dụ. Tổng thời gian phụ thuộc full/incremental data, CPU/disk, băng thông, dịch vụ bên ngoài, DNS và thời gian test.

### 12.3. Thực hiện chuyển traffic

1. Giữ nguồn để có thể rollback, nhưng **không tiếp tục nhận write**.
2. Xác nhận đích có checkpoint dữ liệu phù hợp.
3. Khi kiến trúc hỗ trợ và consistency an toàn, thử một phần traffic/canary.
4. Kiểm tra 5xx, p95, queue depth, database connections và giao dịch test.
5. Mở rộng traffic theo quyết định được phê duyệt.
6. Theo dõi source có còn nhận request hay không; xử lý connection cũ.
7. Giữ nguồn trong cửa sổ rollback được định nghĩa.

Không bật đồng thời hai writers khi dữ liệu không có cơ chế multi-writer. Hai máy có filesystem riêng có thể phân kỳ ngay khi một request mới được ghi.

## 13. Rollback và dọn tài nguyên

### 13.1. Điều kiện kích hoạt rollback

Các ngưỡng cần thống nhất trước:

- ECS không boot hoặc hệ thống file lỗi.
- Application không chạy, latency/error rate vượt SLO.
- Không kết nối được database/OSS/đối tác.
- Thiếu dữ liệu, ledger không khớp, duplicate transactions.
- Bảo mật thất bại nghiêm trọng.
- Tải vượt năng lực và không có phương án mở rộng trong giới hạn RTO.

### 13.2. Quy trình rollback

1. Incident commander ghi quyết định và mốc UTC.
2. Chặn ghi tại ECS đích, dừng worker/cron và drain traffic.
3. Thu transaction, upload, message và payment events đã phát sinh sau cutover.
4. Phân loại dữ liệu nào cần reverse sync/reconciliation, không tự overwrite source.
5. Xác minh source đã ở trạng thái nhất quán để tiếp tục phục vụ.
6. Chuyển DNS/ALB/traffic về source có kiểm soát.
7. Xác nhận business SLO và không có hai writers.
8. Giữ log/backup/images và lập postmortem.

Nếu dữ liệu nguồn không thể nhận lại transaction mới một cách an toàn, có thể cần **forward-fix** ở ECS thay vì rollback toàn bộ. Không coi rollback là thao tác đổi DNS đơn giản.

### 13.3. Dọn tài nguyên sau thành công hoặc lỗi

- Ghi CMDB/ownership mới, backup và monitoring trên ECS.
- Thu hồi activation codes, firewall exceptions và quyền migration tạm.
- Kiểm tra intermediate ECS/disk/image/snapshot của task.
- Đối chiếu bill ECS, disk, image, snapshot và network.
- Giữ source/backup đủ retention và hoàn thành decommission sau phê duyệt.

SMC thường tự giải phóng tài nguyên trung gian khi migration thành công, nhưng **task lỗi có thể để lại intermediate ECS hoặc disk và tiếp tục tính phí**. Không xóa resource khi task còn chạy, và không xóa backup/đích quan trọng nếu chưa xác minh ID và được duyệt.

## 14. Các trường hợp đặc biệt

### 14.1. Giới hạn Windows migration ngoài Trung Quốc đại lục

Theo tài liệu **Migrate servers to ECS** cập nhật **28/10/2026**, SMC không còn hỗ trợ di chuyển **Windows server trực tiếp đến destination ECS instance ở region ngoài Chinese mainland** kể từ sau **23:59 (UTC+8) ngày 30/11/2025**.

Do đó:

- Không áp dụng các bài hướng dẫn cũ cho Windows direct-to-instance ở vùng này.
- Xem tùy chọn **ECS custom image** hoặc cách chuyển khác khi OS/region tương ứng còn được hỗ trợ.
- Kiểm tra thông báo mới của SMC, bản quyền Windows và third-party license.
- Không suy diễn thành “SMC không còn hỗ trợ mọi kịch bản Windows”.

### 14.2. Linux filesystem và hardware binding

Các tình huống cần thử kỹ:

- Bootloader, kernel driver, EFI/BIOS và filesystem.
- LVM, encrypted disks, RAID, shared disks, special mountpoints.
- Filesystem entries trong **fstab**, NIC naming hoặc IP cũ.
- SELinux, firewall và OS hardening.
- Phần mềm phụ thuộc CPU/hardware fingerprint, MAC hoặc USB device.
- Scripts chạy khi boot và các jobs mang tác dụng phụ.

Với workload phức tạp, ưu tiên migration test + boot rehearsal và xác minh license/vendor trước ngày cutover.

### 14.3. Batch migration

Với nhiều máy, có thể tổ chức các **waves**:

~~~mermaid
flowchart LR
    W0["Wave 0: Network, IAM, monitoring"] --> W1["Wave 1: App stateless test"]
    W1 --> W2["Wave 2: DB/data readiness"]
    W2 --> W3["Wave 3: Workers và cutover"]
    W3 --> W4["Wave 4: Verify và decommission"]
~~~

Đây chỉ là một trình tự minh họa; trong một số kiến trúc DB cần được chuẩn bị trước app. SMC có khả năng **workgroup/batch migration** theo điều kiện hỗ trợ, nhưng vẫn cần một runbook điều phối tầng ứng dụng và nguồn dữ liệu.

## 15. Chi phí và giám sát tiến trình

### 15.1. Những khoản phí thường bị quên

SMC được tài liệu Alibaba Cloud mô tả là **dịch vụ tự thân miễn phí**, nhưng nguồn lực được tạo hoặc sử dụng trong quá trình migration có thể phát sinh phí.

| Hạng mục | Nguồn phí | Kiểm soát |
| --- | --- | --- |
| Intermediate ECS/disk | Migration task và dữ liệu tạm | Theo dõi job, cleanup khi lỗi |
| ECS đích | Instance hours, system/data disks | Right-size, billing mode |
| Snapshots/custom images | Storage và số bản được giữ | Retention phù hợp |
| Network | Traffic Internet/private/cross-region | Đo bandwidth và bảng giá |
| ALB/EIP/NAT | Kết nối ứng dụng sau cutover | Chỉ cấp resource cần thiết |
| Backup/DR | Snapshot/log/retention | Theo RPO/RTO |
| Nhân sự và downtime | Test, change window, khôi phục | Có rehearsal và runbook |

Không đưa giá cố định vào template; phụ thuộc region, data size, thời điểm và loại resource. Khi task thất bại, kiểm tra intermediate resources còn tồn tại để tránh chi phí kéo dài.

### 15.2. Metric và log cần xem

- Migration source online/offline và task status.
- Progress, throughput, estimated remaining time, errors/retries.
- Disk comparison duration và source CPU/disk/network load.
- Quota, ECS intermediate/target, snapshot/image usage.
- ECS boot, OS errors, disk mounts, service health.
- Application p95/p99, request errors, queue backlog.
- Database consistency/checkpoint và business validation.
- Traffic đến nguồn/đích sau DNS switch.

Có thể kết hợp SMC console, ECS, CloudMonitor, SLS và hệ thống giám sát ứng dụng đã triển khai. Không mặc định mọi metric đều có sẵn một cách tự động.

## 16. Bài thực hành: migrate Linux VM lab sang ECS Image

### 16.1. Phạm vi

Một Linux VM thử nghiệm chạy web/API, có một data disk mounted và vài file không nhạy cảm. Mục tiêu dùng SMC tạo **custom image**, tạo ECS mới từ image, kiểm tra ứng dụng và mô phỏng cutover/rollback.

**Không thực hiện trên production và không chọn ECS có dữ liệu quan trọng làm instance đích.** Lab chỉ sử dụng tài khoản, VM và vùng được phép.

### 16.2. Chuẩn bị inventory

| Trường | Giá trị mô tả |
| --- | --- |
| OS | Bản Linux/architecture có trong supported list |
| Source | VM lab, không dữ liệu nhạy cảm |
| App | Web/API trên TCP 8080 |
| Disk | System disk + data disk có mount |
| Destination | ECS Image |
| Network | VPC, private vSwitch, SG, admin path |
| RPO/RTO | Mục tiêu tự chọn và cách đo |
| Backup | Có bản sao nguồn và kết quả restore test |

Lệnh chỉ đọc trên Linux lab:

~~~bash
cat /etc/os-release
uname -m
uname -r
lsblk -f
df -hT
ip addr show
ip route show
~~~

### 16.3. Chuẩn bị Alibaba Cloud

1. Chọn region/zone hỗ trợ SMC, image và ECS type.
2. Tạo VPC, vSwitch và security group không mở cổng quản trị toàn Internet.
3. Kiểm tra RAM permissions, quota, snapshot/ECS billing.
4. Chuẩn bị đường quản trị an toàn khi ECS boot.
5. Tạo danh sách health checks và dữ liệu cần đối chiếu.

### 16.4. Import migration source

Trong SMC console, chọn **Import Source Servers**, phương thức CLI hoặc client phù hợp. Chạy activation command do console tạo trên VM được phép, không lưu mã trong báo cáo. Xác minh source online, OS và disk nhận diện đúng.

### 16.5. Migration test và full copy

Nếu chức năng hỗ trợ với VM lab Linux, chọn **Test Only** cho ECS Image, xem Critical/Warning và xử lý lỗi. Sau khi có kết quả đạt yêu cầu, tạo migration task full. Ghi thời gian, progress, dữ liệu chuyển, throughput và image ID.

### 16.6. Thử incremental

Tạo một file có nội dung trong **thư mục dữ liệu được cấu hình migrate**, ví dụ:

~~~bash
# Thay /srv/migration-lab bằng thư mục thực sự đã được phép.
date -u > /srv/migration-lab/change-marker.txt
sha256sum /srv/migration-lab/change-marker.txt
~~~

Nếu không có thư mục này, phải tạo/đặt vào mount hợp lệ trước khi chạy (theo quyền quản trị VM lab). Không dùng mặc định /tmp nếu SMC bỏ qua thư mục tạm hoặc hệ thống dọn file. Sau đó chạy incremental theo tính năng đã bật, chốt nguồn ở trạng thái không ghi và thực hiện final sync.

### 16.7. Tạo ECS và kiểm thử

- Tạo ECS mới từ custom image, chọn network/disk và instance type phù hợp.
- Xác minh boot, service, logs, mounts, IP/route và dữ liệu.
- Đối chiếu hash của file marker giữa nguồn tại mốc chốt và ECS.
- Kiểm tra health endpoint, cơ chế đăng nhập, dữ liệu, quyền và backup.
- Chạy một lần thử tải lab, đo latency/error rate.

### 16.8. Cutover/rollback lab

Chuyển hostname/entrypoint thử tới ECS theo hướng dẫn được phép. Xác minh source và target không cùng nhận write. Mô phỏng ứng dụng ECS không đáp ứng và chạy rollback về VM lab theo runbook. Nếu ECS đã có write mới, phải đối soát dữ liệu trước khi mở lại source.

### 16.9. Bằng chứng hoàn thành

| Mục | Bằng chứng |
| --- | --- |
| Inventory | OS, disks, mounts, dependency map |
| Backup | Backup nguồn và thử phục hồi |
| Security | IAM, firewall, activation code được bảo vệ |
| SMC source | Source ID/online và thông số đúng |
| Test | Report và remediations |
| Migration | Full/incremental task status, image ID, thời gian |
| ECS | Boot, network, disk, service health |
| Data | Checksum và kiểm tra nghiệp vụ |
| Cutover | Timeline, traffic và SLO |
| Rollback | Trigger, thực hiện và reconciliation |
| Cost | ECS/image/snapshot/network và cleanup |

## 17. Lỗi thường gặp và cách phòng tránh

1. **Bắt đầu migrate chưa inventory:** thiếu disk, mount, license hoặc API dependency.
2. **Chọn ECS instance có dữ liệu quan trọng:** data đích có thể bị ghi đè.
3. **Tin rằng SMC Completed nghĩa app hoàn chỉnh:** chưa kiểm tra boot, data, network và SLO.
4. **Bỏ qua thông báo Windows regional restriction:** kịch bản direct-to-instance đã ngừng hỗ trợ ở một số region.
5. **Không chạy migration test nếu hỗ trợ:** lỗi boot xuất hiện vào ngày cutover.
6. **Data disk không mount:** không được đưa sang đích.
7. **Tắt SMC client hoặc sửa intermediate ECS đang chạy:** lỗi migration.
8. **Không đo disk I/O và throughput:** full/final sync kéo dài hơn window.
9. **Cho MySQL tiếp tục ghi nhưng không có checkpoint:** transaction không nhất quán.
10. **Nhấn complete incremental quá sớm:** job không sync thêm được.
11. **Không cập nhật DNS/IP/SG/allowlist:** máy chạy nhưng client không kết nối.
12. **Source và target cùng chạy cron/consumer:** gây duplicate side effects.
13. **Rollback chỉ bằng đổi DNS:** dữ liệu đích mới có thể bị mất.
14. **Không bảo vệ image/snapshot:** lộ credentials và dữ liệu hệ thống nguồn.
15. **Quên license/drivers:** app không chạy do đổi hardware fingerprint.
16. **Không dọn intermediate resource khi job lỗi:** tiếp tục tính phí.
17. **Không bật backup, monitoring và IAM trên ECS:** migration thành công nhưng vận hành kém tin cậy.

## 18. Checklist trước khi triển khai thực tế

- [ ] Mục tiêu kinh doanh, RPO/RTO, downtime và owner được phê duyệt.
- [ ] Đã chọn SMC đúng kịch bản; nếu chỉ chuyển DB đã cân nhắc DTS/DB tools.
- [ ] Inventory OS/architecture/disk/partition/mountpoints và dependency map đầy đủ.
- [ ] Region, client version, Windows/Linux restrictions và license đã được kiểm tra.
- [ ] Có backup nguồn đã thử restore và rollback runbook.
- [ ] ECS class, VPC, vSwitch, SG, route, RAM, quota và billing đủ điều kiện.
- [ ] Chọn ECS Image khi cần thử an toàn; không ghi đè ECS chứa dữ liệu.
- [ ] Activation code, SMC client, IAM và mạng được quản lý an toàn.
- [ ] Migration source online và các disk quan trọng được nhận diện đúng.
- [ ] Migration test đã chạy nếu hỗ trợ; Critical findings được xử lý.
- [ ] Full/incremental và final sync có checkpoint và bằng chứng.
- [ ] Database, uploads, queue, cron và external side effects có phương án nhất quán.
- [ ] ECS boot, mounts, services, log, TLS, network và health đạt tiêu chí.
- [ ] Có Go/No-Go, rollback triggers và người phê duyệt cutover.
- [ ] Không có hai writer/worker chạy đồng thời ngoài thiết kế.
- [ ] Monitoring, backup, security hardening và chi phí đã được kiểm tra.
- [ ] Intermediate ECS/disk/image/snapshot được quản lý theo trạng thái task.
- [ ] CMDB, ownership và decommission source được hoàn tất theo chính sách.

**Kết luận:** SMC là công cụ phù hợp cho nhiều bài toán **rehost server lên Alibaba Cloud ECS**, nhưng thành công không chỉ là copy disk 100%. Một migration đáng tin cần **kiểm kê đúng, đích tương thích, bảo vệ dữ liệu, test trước, full/incremental với cutover chốt ghi, xác minh nghiệp vụ, kế hoạch rollback và vận hành hậu chuyển**. Quy trình thực hành là **inventory → thiết kế đích → import → migration test → full/incremental → quiesce/final sync → verify → cutover → monitor → decommission**.

## 19. Tài liệu tham khảo

- [Alibaba Cloud SMC — Server migration guide](https://www.alibabacloud.com/help/en/smc/user-guide/server-migration-guidelines) — Workflow, nguồn/đích và nguyên lý.
- [Alibaba Cloud SMC — Migrate servers to ECS](https://www.alibabacloud.com/help/en/smc/user-guide/migrate-the-source-server-to-the-ecs-instance) — Import, cấu hình, rủi ro ghi đè và Windows restriction.
- [Alibaba Cloud SMC — Incremental server migration](https://www.alibabacloud.com/help/en/smc/use-cases/migrate-incremental-data-from-a-source-server) — Incremental/final sync và xác minh image.
- [Alibaba Cloud SMC — Configure a migration test](https://www.alibabacloud.com/help/en/smc/user-guide/configuration-migration-walkthrough) — Test Only, Test and Migrate và hạn chế.
- [Alibaba Cloud SMC — Quick Start](https://www.alibabacloud.com/help/en/smc/user-guide/quick-start) — Các kịch bản SMC và agentless VMware.
- [Alibaba Cloud SMC — Estimate migration time](https://www.alibabacloud.com/help/en/smc/use-cases/estimate-the-time-required-for-migration-and-test-the-data-transfer-speed) — Thời gian, băng thông và kiểm thử truyền.
- [Alibaba Cloud ECS](https://www.alibabacloud.com/help/en/ecs/) — Images, disks, regions, security.
- [Alibaba Cloud Data Transmission Service](https://www.alibabacloud.com/help/en/dts/) — Chuyển database.
- [Alibaba Cloud Resource Access Management](https://www.alibabacloud.com/help/en/ram/) — Phân quyền và identity.

**Mốc đối chiếu:** Các quy trình SMC trọng yếu trong bài đã được kiểm tra với tài liệu Alibaba Cloud cập nhật đến **tháng 10/2026**. Trước triển khai production phải kiểm tra lại phiên bản client, OS, region, quota và tính năng hỗ trợ hiện hành. Số liệu, tên máy và thời gian minh họa không đại diện cấu hình hoặc cam kết mặc định của Alibaba Cloud.
