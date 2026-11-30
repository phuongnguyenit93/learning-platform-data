# Scaling configuration, launch template và image version trong Alibaba Cloud Auto Scaling

Giả sử hệ thống **orders-api** chạy trên ba máy ảo ECS tại Singapore. Khi lượng yêu cầu tăng, Alibaba Cloud Auto Scaling cần tạo thêm các máy có **cùng phiên bản ứng dụng, hệ điều hành, quyền RAM, cấu hình đĩa và mạng**. Nếu nhóm vận hành tạo máy thủ công, mỗi máy có thể dùng một image khác nhau hoặc thiếu cấu hình bảo mật. Nhưng nếu chỉ thay image trong template, các máy đã chạy từ trước **không tự chuyển sang phiên bản mới**. Đây là lý do phải hiểu đúng ba khái niệm: **scaling configuration**, **launch template** và **image version**.

Bài học nằm trong chương **Co giãn và lựa chọn compute** của mô-đun **CLOUD_PROVIDERS_ALIBABA**. Nội dung áp dụng cho việc xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ mạng VPC, ECS, RAM, OSS, cơ sở dữ liệu đến container, serverless, giám sát và quản lý chi phí. Trọng tâm là thiết kế nguồn cấu hình tạo máy ổn định, lựa chọn khả năng mở rộng, cập nhật image an toàn và giữ khả năng khôi phục khi triển khai lỗi.

**Phạm vi:** tài liệu tập trung vào **ECS-type scaling group** của Alibaba Cloud Auto Scaling và hai nguồn cấu hình được tài liệu cập nhật năm 2026 hỗ trợ. Một số tính năng cũng áp dụng cho nhóm **ECI**, nhưng launch template chỉ dùng trực tiếp làm nguồn cho **ECS-type scaling group**. Các tên, ID, region, số lượng node và chi phí ở ví dụ là giả định học tập; cần tra thông tin thật trước khi triển khai.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **scaling group**, **instance configuration source**, **scaling configuration**, **ECS launch template**, **image ID** và **launch template version**.
2. Chọn loại nguồn cấu hình phù hợp với ECS/ECI, yêu cầu validate tham số, cách quản lý version và phương thức thanh toán.
3. Giải thích vì sao **image version** cần gắn với một ImageId cụ thể và vì sao đổi tên image hoặc đổi default template version không tự nâng cấp máy đang chạy.
4. Thiết kế quy trình **image build → test → version pinning → scale-out → instance refresh/rolling update → rollback**.
5. Kiểm tra cấu hình VPC, vSwitch nhiều zone, security group, RAM role, user data, system disk và những giới hạn có thể khiến scale-out thất bại.
6. Phối hợp Auto Scaling với health check, ALB, lifecycle hook, kiểm toán thay đổi và tối ưu chi phí.

## 2. Các khái niệm cần đặt đúng chỗ

| Thành phần | Chức năng chính | Ai sử dụng? |
| --- | --- | --- |
| **ECS image** | Bộ dữ liệu dùng tạo đĩa hệ thống/khởi tạo máy ảo, gồm OS và có thể gồm ứng dụng | ECS khi tạo VM |
| **ImageId** | Định danh của một image cụ thể | Scaling configuration, launch template, API tạo ECS |
| **Launch template** | Tập thông số tái sử dụng để tạo ECS | ECS RunInstances, Auto Scaling, một số công cụ provisioning |
| **Launch template version** | Bản chụp thông số bất biến của một launch template | Luồng triển khai dùng một version xác định |
| **Scaling configuration** | Nguồn cấu hình tạo ECS/ECI thuộc một scaling group | Auto Scaling khi cần tạo instance |
| **Scaling group** | Phạm vi quản lý số lượng instance, VPC/vSwitch, health, scale-in và các chính sách liên quan | Auto Scaling controller |
| **Scaling rule / scheduled task** | Quyết định khi nào tăng/giảm số máy | Auto Scaling controller |
| **ALB / SLB health check** | Chọn backend nào sẵn sàng nhận traffic | Load balancer và Auto Scaling tùy cấu hình |
| **Instance refresh** | Thay instance cũ bằng instance mới theo cấu hình/image mục tiêu | Auto Scaling trên ECS-type group |
| **Rolling update** | Cập nhật image hoặc chạy script/OOS theo từng batch trên instance đang có | Auto Scaling + OOS |

### Sơ đồ tổng quát

~~~mermaid
flowchart TD
    RULES["Scaling rule / schedule / health replacement"] --> GROUP["ECS scaling group: min / max / expected"]
    GROUP --> SOURCE{"Một nguồn cấu hình tạo instance đang active"}
    SOURCE -->|Cách A| CFG["Scaling configuration"]
    SOURCE -->|Cách B| LT["ECS launch template + effective version"]
    CFG --> IMAGE["ImageId cụ thể"]
    LT --> IMAGE
    IMAGE --> VM["ECS instance mới"]
    GROUP --> VM
    VM --> CHECK["Boot / readiness / ALB health"]
    CHECK --> SERVICE["In Service: nhận traffic"]
    REFRESH["Instance refresh"] -->|Thay từng nhóm máy cũ| VM
~~~

**Điểm phân biệt quan trọng:** *scaling rule* quyết định **thay đổi bao nhiêu máy**, còn *instance configuration source* quyết định **máy mới có cấu hình gì**. Cùng một scaling rule có thể tạo các node khác nhau nếu nguồn cấu hình được đổi qua các lần triển khai.

## 3. Scaling group và nguồn cấu hình tạo instance

**Scaling group** quy định giới hạn số lượng instance, mạng và nhiều quy tắc quản lý. Ví dụ trong lab:

~~~yaml
# PSEUDO-CONFIG: minh họa ý định, không phải YAML cho OpenAPI/Terraform.
group_name: orders-api-prod-sg
region: ap-southeast-1
group_type: ECS
vpc_id: "<vpc-id-thuc-te>"
vswitch_ids:
  - "<vswitch-zone-a>"
  - "<vswitch-zone-b>"
minimum_instances: 2
maximum_instances: 8
expected_instances: 3
configuration_source: "scaling-config-orders-v1"
health_check: "ECS and configured load-balancer checks"
~~~

**Expected Number of Instances** là tính năng mục tiêu số lượng được bật/cấu hình theo hướng dẫn của dịch vụ. Không phải mọi group đều bật tính năng này; khi bật, expected phải nằm trong khoảng **minimum ≤ expected ≤ maximum**. Group với expected=3 sẽ cố duy trì số lượng instance theo chức năng được hỗ trợ, song vẫn có thể thiếu máy tạm thời nếu không đủ inventory, quota, quyền hoặc lỗi image.

### 3.1 Ba cách chuẩn bị nguồn cấu hình

Theo tài liệu Auto Scaling 2026, có ba cách thông dụng:

1. **Create from Scratch:** tạo group trước, sau đó tạo và kích hoạt một scaling configuration.
2. **Select Existing Instance:** dịch vụ trích xuất một số tham số của ECS hiện có và tự tạo scaling configuration; **không tự tạo image mới**. Nếu image gốc được trích xuất rồi bị xóa, scale-out sau này có thể lỗi.
3. **Launch Template:** chọn launch template đã có trong ECS console; group dùng cấu hình và effective version của template khi tạo máy mới.

Một group chỉ có **một instance configuration source đang hiệu lực** tại một thời điểm. Chọn kích hoạt nguồn mới có thể làm nguồn cũ không còn được dùng để tạo máy mới. **Chỉ một launch template** có thể được gắn cho một scaling group dưới cơ chế này.

### 3.2 Cấu hình group có thể ghi đè thông số trong template

Không nên coi launch template là nguồn quyết định tuyệt đối mọi field:

- **VPC/vSwitch** và khả năng chọn zone để scale-out chịu ràng buộc bởi **scaling group**; cấu hình group có thể ghi đè các thông số mạng của template theo quy tắc được hỗ trợ.
- Một số thông số trong launch template là **tùy chọn**; nếu thiếu tham số thiết yếu như ImageId, instance type hoặc security group trong tổ hợp cuối cùng, yêu cầu tạo ECS có thể thất bại.
- Scaling configuration có **kiểm tra tham số bắt buộc khi tạo**, giúp phát hiện nhiều lỗi từ sớm.
- Khi cần nhiều instance type để tránh hết hàng ở zone, scaling configuration và **Extend Launch Template** có cơ chế cấu hình khác nhau.

Nên lưu bản ghi **effective configuration** của group: group ID, source type, scaling configuration ID hoặc LaunchTemplateId + effective version, ImageId, VPC, vSwitch, RAM role, security group, type candidates và billing method.

## 4. Scaling configuration: tạo cấu hình cho Auto Scaling

**Scaling configuration** là bản mô tả cấu hình mà Auto Scaling sử dụng để tạo **ECS hoặc ECI** trong một group. Với ECS-type group, cấu hình thường gồm:

| Nhóm trường | Ví dụ | Tại sao quan trọng? |
| --- | --- | --- |
| Image | `ImageId=<image-id>` | Xác định OS và ứng dụng mới được tạo |
| Compute | Instance type hoặc danh sách instance type | Tài nguyên CPU/RAM, khả năng mở rộng khi một type hết hàng |
| Storage | System disk category/size, data disk | Hiệu năng khởi động, dữ liệu tạm và phí |
| Security | Security group, key pair, RAM role | Lưu lượng mạng và quyền gọi API |
| Network | Public bandwidth/charge type, ENI khi hỗ trợ | Quyết định khả năng kết nối và phí traffic |
| Bootstrap | User data / initialization | Cấu hình dịch vụ, agent, đăng ký với hệ thống |
| Billing | Pay-as-you-go hoặc Spot | Chi phí và khả năng instance bị thu hồi |
| Governance | Tags, resource group, KMS encryption | Truy vết, phân quyền, cost allocation |

### 4.1 Vòng đời của scaling configuration

~~~mermaid
stateDiagram-v2
    [*] --> Created: Create scaling configuration
    Created --> Pending: Chưa kích hoạt
    Pending --> Active: Apply / Enable
    Active --> Pending: Kích hoạt cấu hình khác
    Pending --> Deleted: Xóa khi đủ điều kiện
    Active --> Active: Modify / Edit Image (khi được hỗ trợ)
~~~

Sơ đồ mô tả ý niệm sử dụng; một số giao diện cho biết trạng thái **Active** hoặc **Pending**, và các thao tác chỉnh sửa/xóa phụ thuộc giới hạn hiện hành. Auto Scaling cho phép group có **nhiều cấu hình đã tạo nhưng chỉ một cấu hình Active**. Tài liệu quản lý công bố giới hạn **70 scaling configurations/group** tại thời điểm viết.

### 4.2 Scaling configuration có thể sửa nhưng không có version bất biến

Điểm dễ nhầm: **scaling configuration không phải một launch template được version hóa theo kiểu immutable**. Auto Scaling có thể cho **Modify**, **Edit Image** hoặc **Modify Instance Type** trên cấu hình, kể cả image trong Active/Pending. Những thay đổi này **không khôi phục được chỉ bằng chọn một version cũ của chính cấu hình đó**. Muốn rollback an toàn, giữ **một cấu hình riêng mang tên phiên bản**, ví dụ `orders-api-sc-2026-11-29-v1`, và tạo cấu hình mới `...-v2`.

Theo tài liệu cập nhật tháng 9/2026, có hai cách cập nhật image của scaling configuration:

- **Manual image update:** tạo custom image mới, sau đó đổi image trên cấu hình.
- **Automatic image update task:** Auto Scaling/OOS tạo custom image từ ECS mẫu, rồi thay ImageId trong scaling configuration theo lịch hoặc một lần.

Cập nhật image trên cấu hình đang active có thể khiến **lần scale-out tiếp theo dùng image mới**, nhưng **những VM đã tạo trước đó vẫn chạy image ứng dụng cũ** cho đến khi có quy trình cập nhật chúng.

### 4.3 Khi nào nên chọn scaling configuration?

Chọn khi nhóm dùng **ECS hoặc ECI**, muốn **validate đủ tham số ngay lúc tạo** và đang dùng **Pay-as-you-go/Spot**. Dùng cho hệ thống đơn giản hoặc những group chưa có launch template dùng chung. Có thể cấu hình **nhiều instance type (tối đa 20 theo tài liệu)** để giảm rủi ro scale-out thất bại khi một loại ECS khan hàng.

**Không nhầm nhiều instance type với nhiều image:** một scaling configuration có thể đưa ra nhiều instance type ứng viên, nhưng mỗi lần khởi tạo vẫn phải dùng image tương thích với kiến trúc CPU và các ràng buộc khác của type đã chọn.

## 5. ECS launch template và các phiên bản bất biến

**ECS launch template** lưu tham số khởi tạo ECS có thể sử dụng lại cho lệnh `RunInstances`, provisioning và ECS-type scaling groups. Mỗi template có một **LaunchTemplateId**; các phiên bản của nó được đánh số tự động từ **1**, tăng dần.

~~~text
LaunchTemplateId: lt-orders-api        (tên này chỉ minh họa)
  Version 1 -> ImageId img-orders-20261101
               InstanceType family-A
               RAM role orders-runtime

  Version 2 -> ImageId img-orders-20261120
               InstanceType family-A
               RAM role orders-runtime

  Version 3 -> ImageId img-orders-20261129
               InstanceType family-B
               RAM role orders-runtime

DefaultVersion = 2    # Một version được đánh dấu mặc định
LatestVersion  = 3    # Version mới nhất được tạo
EffectiveVersion của scaling group = 2 (ví dụ đã pin)
~~~

Tên `lt-orders-api`, `img-orders-...`, family-A/B là ký hiệu minh họa, **không phải ID Alibaba Cloud**. Khi thực hành, lấy đúng `LaunchTemplateId`, `VersionNumber` và `ImageId` được ECS API/console trả về.

### 5.1 Quy tắc version

1. **Mỗi version không thể sửa tại chỗ.** Muốn thay cấu hình, tạo **version mới** từ version hiện có hoặc từ cấu hình khởi tạo khác.
2. **Version number tăng tự động**, không gán thủ công; version đầu tiên là **1**.
3. Theo tài liệu ECS cập nhật tháng 9/2026, một launch template hỗ trợ **tối đa 30 versions**, tài khoản hỗ trợ **tối đa 30 launch templates/region** theo giới hạn được công bố.
4. Có thể chọn một version làm **default**; **default không nhất thiết là latest**.
5. Khi gọi `RunInstances` qua template và **không chỉ định LaunchTemplateVersion**, dịch vụ dùng **default version**. Trong Auto Scaling, cần xem **effective version được cấu hình thực tế**; không tự suy ra nó luôn chạy latest.
6. **Không thể xóa default version** trước khi đổi default sang version khác. Xóa template cũng xóa các phiên bản template, nhưng **không tự xóa những ECS đã được tạo từ template**.
7. **Tất cả tham số trong template có thể là tùy chọn**; một template tạo hợp lệ chưa chắc đủ ImageId, type hay SG để scale-out thành công.

### 5.2 Khi nào nên chọn launch template?

Chọn khi doanh nghiệp:

- Đã có **ECS launch templates** dùng chung cho provisioning/IaC.
- Muốn truy vết từng thay đổi qua **version bất biến**, dễ so sánh và quay về version đã biết tốt.
- Cần trường hợp **subscription billing** được hỗ trợ trong nguồn launch template.
- Muốn quản lý các cấu hình khởi tạo phức tạp đã đóng gói một cách có hệ thống.

Nếu cần **nhiều instance types** khi dùng template, sử dụng tính năng **Extend Launch Template** theo giới hạn của Auto Scaling, không giả định một trường InstanceType duy nhất trong template tạo được nhiều loại VM.

## 6. So sánh nhanh hai nguồn cấu hình

| Tiêu chí | Scaling configuration | ECS launch template |
| --- | --- | --- |
| Dùng cho group loại nào? | **ECS và ECI** | **ECS** |
| Khả năng dùng độc lập ngoài Auto Scaling | Chủ yếu là nguồn của group | **Có**, cho ECS provisioning/RunInstances |
| Kiểm tra đủ tham số khi tạo nguồn | **Có**, các trường thiết yếu được validate | **Không bắt buộc**, nhiều trường tùy chọn |
| Có version bất biến? | Không; cần tự đặt tên/copy config | **Có**, version 1, 2, 3… |
| Sửa cấu hình đang dùng? | Có thao tác Modify/Edit Image, thay đổi khó rollback tự động | Tạo **version mới**, rồi chọn effective version |
| Nhiều instance type | Tối đa 20 ứng viên theo docs | Cần **Extend Launch Template** |
| Billing methods | Pay-as-you-go, Spot | Subscription, Pay-as-you-go, Spot |
| VPC/vSwitch | Lấy theo scaling group | Group có thể override các giá trị template |
| Rủi ro chính | Edit trực tiếp làm mất baseline rollback | Tham số thiếu hoặc dùng sai effective/default version |
| Cách quản trị phù hợp | Tạo cấu hình mới cho mỗi bản phát hành | Pin version cụ thể theo môi trường |

**Lựa chọn thực tế:** một ứng dụng lab nhỏ có thể dùng scaling configuration để được kiểm tra field ngay từ đầu. Với pipeline phát hành chuẩn hóa và cần theo dõi thay đổi chi tiết, **launch template version + image ID đã xác thực** thường giúp việc audit/rollback dễ hơn.

## 7. Image version: hiểu đúng image ID và ứng dụng bên trong

Một **ECS image** chứa hệ điều hành và, với custom image, có thể chứa runtime, agent và bản build ứng dụng. Mỗi image được Alibaba Cloud nhận diện bằng **ImageId**. ImageName/description/tags chỉ giúp tra cứu; **không dùng tên image hoặc chuỗi “latest” như định danh triển khai có thể tái lập**.

Ví dụ sổ phát hành nội bộ:

| Release | Application build | ImageId thực tế | Launch template version | Trạng thái |
| --- | --- | --- | --- | --- |
| `orders-api-1.7.0` | Git commit `a1b2c3d` | `<image-id-A>` | `v1` | Đã kiểm thử |
| `orders-api-1.7.1` | Git commit `e4f5a6b` | `<image-id-B>` | `v2` | Candidate |
| `orders-api-1.8.0` | Git commit `c7d8e9f` | `<image-id-C>` | `v3` | Chưa triển khai |

Lưu ý: **application version**, **custom image ID** và **launch template version** là ba khái niệm độc lập. Đổi commit hoặc build ứng dụng không đổi image đã tạo. Tạo image mới không làm template tự tham chiếu tới nó. Tạo template version mới không tự cập nhật các VM đang chạy.

### 7.1 Ba lớp phiên bản và cách liên kết

~~~mermaid
flowchart LR
  SRC["Git commit + build artifact"] --> BUILD["Build / test golden image"]
  BUILD --> IMG["Custom ImageId: image-B"]
  IMG --> TPL["LaunchTemplate version 2"]
  TPL --> SG["Scaling Group: effective version 2"]
  SG --> NEW["New ECS instance"]
  OLD["Existing ECS from version 1"] -.->|"Không tự đổi image"| OLD
  REFRESH["Instance refresh"] -->|"Thay VM"| OLD
  REFRESH --> NEW
~~~

Muốn **reproducible deployment**, lưu đầy đủ:

~~~yaml
# Release manifest minh họa; không phải tệp cấu hình Alibaba Cloud bắt buộc.
service: orders-api
environment: production
region: ap-southeast-1
application_version: "1.7.1"
git_commit: "e4f5a6b"
os_base: "supported-linux-image-build-2026-11"
image_id: "<real-image-id-B>"
scaling_group_id: "<real-scaling-group-id>"
source_type: "launch-template"
launch_template_id: "<real-template-id>"
launch_template_version: 2
validated_at_utc: "2026-11-29T00:00:00Z"
~~~

Mục đích manifest là kiểm toán “vì sao máy A và máy B khác nhau?”. Không lưu RAM AccessKey, mật khẩu, TLS private key hoặc token vào image/manifest.

### 7.2 Golden image và bootstrap

Có hai chiến lược:

| Chiến lược | Lợi ích | Hạn chế |
| --- | --- | --- |
| **Bake image chứa app/runtime** | Boot nhanh, tạo VM nhất quán, giảm phụ thuộc repository bên ngoài | Cần pipeline build image và kiểm soát phiên bản |
| **Image OS tối giản + user data/cloud-init tải app** | Thay app linh hoạt, image dùng lại được | Boot lâu hơn, phụ thuộc network/package registry, dễ bị drift nếu tải “latest” |

Trong production có Auto Scaling, ưu tiên **image được kiểm thử** hoặc **bootstrap được pin bằng artifact version + checksum**. Tránh bootstrap từ URL “latest” vì hai máy tạo cách nhau một giờ có thể nhận hai bản build khác nhau dù chung LaunchTemplateVersion.

### 7.3 Cập nhật image không tương đương backup

- Tạo custom image giúp dựng lại VM theo cấu hình đã đóng gói.
- **System/data disks**, snapshot và dữ liệu trên RDS/OSS có vòng đời riêng; phải xác định phần nào nằm trong image và phần nào được externalize.
- Không bake session, đơn hàng, dữ liệu cá nhân, private key hoặc secrets vào image phân phối nhiều VM.
- Dữ liệu nghiệp vụ nên nằm trên dịch vụ lưu trữ/DB phù hợp (ví dụ RDS, OSS, Redis/NAS tùy yêu cầu); ECS nodes của scaling group nên có thể **thay thế**.
- Kiểm tra **image permissions** khi dùng shared image, region replication hoặc cross-account; image không được phép dùng sẽ làm scale-out thất bại.

## 8. Ba thời điểm thay đổi cấu hình và tác động

| Thay đổi | Instance **mới tạo sau thay đổi** | Instance **đã chạy** |
| --- | --- | --- |
| Kích hoạt scaling configuration mới | Dùng config mới trong scale-out | Vẫn theo image/cấu hình khi được tạo |
| Edit Image trên scaling configuration active | Scale-out tiếp theo dùng ImageId mới | Không tự thay OS/app |
| Tạo launch template version 2 | Chưa đổi cho group nếu vẫn dùng effective version 1 | Không đổi |
| Chuyển effective version của group sang v2 | Scale-out tiếp theo lấy v2 | Không tự đổi |
| Đổi default version của ECS launch template | Những lệnh dùng **default** có thể nhận version khác | Không đổi |
| Chạy **instance refresh** | Tạo VM mới từ cấu hình đích để thay VM cũ | Bị thay dần theo policy |
| Chạy **rolling update** | Cần đối chiếu source nếu muốn scale-out dùng image mới | Cập nhật tại chỗ theo từng batch |

**Bài học quan trọng:** “Đã đổi template sang image mới” chỉ chứng minh **nguồn tạo máy mới** đã thay đổi. Để kết luận production hoàn tất nâng cấp, phải kiểm tra **tất cả instance còn In Service**, phiên bản ứng dụng thực tế và trạng thái của ALB.

## 9. Quy trình triển khai thực hành với orders-api

### Bước 1 — Tạo nền tảng mạng và Auto Scaling group

Chuẩn bị VPC, security group và **ít nhất hai vSwitch thuộc hai zone** trong cùng region `ap-southeast-1`, nếu yêu cầu độ sẵn sàng cao và region có hỗ trợ. Tạo ECS-type scaling group và gắn ALB/SLB hoặc cơ chế health check theo sản phẩm đang sử dụng:

~~~text
Region: ap-southeast-1
Group:  orders-api-prod
VPC:    <vpc-id>
vSwitch A: <vsw-id-zone-a>
vSwitch B: <vsw-id-zone-b>
Min: 2 | Max: 8 | Expected: 3 (nếu bật)
Load balancer: orders-api-alb
Scaling policy: chọn dựa trên zone/stock/chi phí
~~~

Hai vSwitch giúp giảm rủi ro không cấp được instance do thiếu inventory tại một zone, nhưng cần chọn **scaling policy** phù hợp (Priority hoặc chính sách khác được hỗ trợ) và verify máy thực tế được phân bố như mong đợi. Mọi ECS phải được phép kết nối tới ALB, RDS và OSS qua security group/route đã cấu hình.

### Bước 2 — Tạo custom image có thể lặp lại

1. Từ một base image được hỗ trợ, cài agent, runtime và ứng dụng theo một pipeline được kiểm soát.
2. Kiểm tra boot, mount disk, readiness `/actuator/health/readiness` hoặc `/readyz`, egress và quyền instance RAM role.
3. Chạy kiểm tra bảo mật, cấu hình systemd/auto-start, đảm bảo không còn key/token, build cache hoặc dữ liệu máy mẫu trong image.
4. Tạo **custom image**, lấy ImageId thực và lưu trong release manifest với Git commit, OS patch level và artifact build.
5. Tạo một ECS từ **chính image mới** trong lab để đo thời gian boot, kiểm tra app/ALB và khả năng tải log; không xem “image tạo thành công” là kiểm thử đủ.

**Nhánh lựa chọn A — Scaling configuration:**

Tại **Auto Scaling console → Scaling Groups → nhóm đích → Scaling Configurations → Create Scaling Configuration**. Chọn Pay-as-you-go, image đã kiểm thử, instance type candidates, security group, RAM role, disk và user data. Kích hoạt cấu hình. Nếu sử dụng IaC/API, tham khảo `CreateScalingConfiguration` rồi `EnableScalingConfiguration` theo tham số của dịch vụ.

**Nhánh lựa chọn B — Launch template:**

Tại **ECS console → Launch Templates → Create Template**, tạo version 1 có các thông số khởi tạo. Với bản mới, chọn **New Version** dựa trên v1 và thay ImageId/những field cần thiết; sau đó tại **Auto Scaling → Scaling Groups → Scaling Configurations → Launch Template**, chọn **effective version** muốn dùng. Chú ý rằng giá trị VPC/vSwitch của group có thể chi phối giá trị trong template.

### Bước 3 — Tạo điều kiện mở rộng phù hợp

Chọn **scaling rule** theo tải thực tế, ví dụ CPU hoặc ALB request rate khi tính năng được hỗ trợ; đặt **min/max/expected**, cooldown và chính sách chọn zone/instance type. Kiểm tra khả năng tăng tải:

~~~text
Đã có 3 ECS -> traffic tăng -> policy yêu cầu 5 ECS
  -> Auto Scaling chọn source hiện active
  -> ECS khởi tạo từ đúng ImageId
  -> bootstrap và health check
  -> những node healthy nhận request qua ALB
~~~

Chọn **cooldown** và ngưỡng scale-in hợp lý để tránh dao động liên tục khi CPU/RPS vượt qua ngưỡng trong thời gian ngắn. Health check và grace period cần đủ dài để VM boot/app warm-up.

### Bước 4 — Kiểm tra first scale-out

Tạo đợt tải có kiểm soát trong lab và quan sát:

| Điểm kiểm tra | Kết quả cần thấy |
| --- | --- |
| Group đã enabled | Có một source Active/effective version được xác nhận |
| Scaling activity | Tạo ECS thành công, không lỗi quota, stock hoặc image |
| ECS mới | Đúng ImageId, instance type, vSwitch/zone, security group |
| Bootstrap | Runtime khởi chạy, không có secret trong user data/log |
| RAM role | SDK có quyền tối thiểu, chỉ truy cập tài nguyên được phép |
| ALB | Backend chuyển Healthy rồi mới nhận traffic |
| App build | Endpoint `/version` trả đúng commit/release, không tiết lộ secrets |
| Billing | CPU/disk/EIP/NAT/traffic mới được gắn đúng tags và cost center |

Nếu ECS ở trạng thái **Running** nhưng ALB báo Unhealthy, không vội sửa image bằng cách tắt health check. Kiểm tra cloud-init, log ứng dụng, outbound tới DB, security group, port và readiness.

## 10. Cập nhật image cho cả nhóm máy đang chạy

### 10.1 Cách 1 — Instance refresh (thay VM cũ bằng VM mới)

**Instance refresh** của Auto Scaling trên ECS-type group tạo **instance mới theo cấu hình hoặc image đích**, rồi thay các instance cũ theo từng nhóm. Đây là cách phù hợp với triết lý **immutable infrastructure**: không sửa thủ công OS/app trên từng server.

Quy trình:

1. Build và test `Image-B`; tạo **scaling configuration mới** hoặc **launch template version mới** và xác nhận effective source.
2. Vào **Auto Scaling → Scaling Group → Instance Refresh**, tạo tác vụ với cấu hình hoặc image đích.
3. Chọn capacity policy: ưu tiên **Create Before Release** để tạo instance mới và kiểm tra đủ khỏe trước khi giải phóng instance cũ.
4. Theo dõi batch mới ở trạng thái sẵn sàng, health ALB, p95 latency, HTTP 5xx, RDS connection và số lượng instance In Service.
5. Nếu có lỗi, **Pause/Roll Back** theo chức năng được hỗ trợ; khôi phục baseline trước đó và kiểm tra ứng dụng/dữ liệu.

Các điểm giới hạn phải kiểm tra:

- Chỉ hỗ trợ **ECS-type scaling group** theo tài liệu tính năng.
- **Không hỗ trợ** group dùng instance reclaim mode **Economical Mode/Force Economical Mode**, hoặc đang dùng **vCPU-based capacity accounting** như tài liệu quy định.
- Chỉ có **một instance refresh hoạt động** mỗi group ở một thời điểm.
- **Min/Max uptime percentage** trong policy quyết định số node tối thiểu còn phục vụ và mức vượt công suất được phép; tạo trước rồi xóa sau có thể làm phí compute tạm tăng.
- Theo tài liệu, **scaling activities tiếp tục hoạt động** trong instance refresh, khác với rolling update.
- **Cancel** khác **Roll Back**: cancel tác vụ không đảm bảo loại bỏ các node mới đã được thay hoặc tạo trước đó.

Ví dụ: group có 4 node, nâng lên `Image-B` theo hai batch, mỗi batch tạo 2 node mới trước khi thu hồi 2 node cũ, miễn là policy, quota và capacity cho phép. Cần bảo đảm ALB, RDS và các dịch vụ phụ thuộc chịu được **lượng kết nối và tài nguyên tạm thời tăng**.

### 10.2 Cách 2 — Rolling update (cập nhật theo batch trên máy đang có)

**Rolling update** có thể thay image, chạy script hoặc cài OOS package cho các instance **In Service** theo từng batch. Theo tài liệu hiện hành:

- Instance được đưa vào **Standby** theo batch; khi gắn SLB, weight của instance Standby được đưa về **0**.
- Scaling processes tạm **bị suspend** trong rolling update rồi khôi phục khi tác vụ kết thúc.
- **Image update** có thể cần restart instance, nên cần cân nhắc rủi ro với session/dữ liệu trên máy.
- Nếu group dùng **scaling configuration**, image trong cấu hình active có thể được cập nhật theo tác vụ; cấu hình inactive không tự được cập nhật.
- Nếu group dùng **launch template**, rolling update **không tự sửa image trong launch template**: phải tạo version mới/chọn effective version riêng nếu muốn các đợt scale-out sau cũng dùng image mới.

Do đó **rolling update không tương đương instance refresh**. Chọn cách dựa trên yêu cầu thay VM, thời gian downtime, loại task, tính tương thích ứng dụng, quyền OOS và khả năng rollback.

### 10.3 Cách 3 — Edit Image/Automatic image update task

Với nguồn scaling configuration, thao tác **Edit Image** hoặc **automatic image update task** thay ImageId cho **những ECS sẽ tạo sau này**. Bản cập nhật tự động có thể tạo custom image từ ECS mẫu và phát sinh **chi phí snapshot**. Sau khi thay nguồn, nếu cần đồng nhất toàn bộ group, vẫn phải có cơ chế cập nhật hoặc thay các instance cũ như ở mục 10.1/10.2.

## 11. Giữ khả năng rollback và tránh drift

### 11.1 Quy trình phát hành đề xuất

~~~mermaid
flowchart TD
    GIT["Commit được duyệt"] --> BUILD["Build artifact + custom image"]
    BUILD --> TEST["Smoke/load/security test"]
    TEST --> MANIFEST["Release manifest: ImageId + config/template version"]
    MANIFEST --> CANARY["Lab / canary scaling group"]
    CANARY --> DECIDE{"Healthy + metrics đạt?"}
    DECIDE -->|Có| PROD["Pin version mới cho production"]
    PROD --> REF["Instance refresh / rolling update"]
    REF --> OBS["Quan sát mọi node + ALB + app"]
    OBS --> DONE["Hoàn tất; lưu baseline rollback"]
    DECIDE -->|Không| PREV["Giữ phiên bản trước"]
    OBS -->|Lỗi| PREV
~~~

### 11.2 Checklist trước khi bấm triển khai

1. **Chụp lại nguồn đang active:** scaling configuration ID hoặc LaunchTemplateId + effective version + ImageId.
2. **Sao lưu baseline:** giữ custom image và phiên bản template/cấu hình cũ còn dùng được; kiểm tra chính sách image lifecycle để không xóa sớm.
3. **Tách state:** không để dữ liệu đơn hàng, session, file upload quan trọng chỉ ở system/local disk của ECS.
4. **Xác minh song song:** ALB đủ backend, hai zone có inventory, quota và ngân sách cho capacity vượt tạm thời.
5. **Làm canary:** cho một phần tải hoặc một nhóm thử nghiệm chạy image mới; theo dõi readiness, CPU/RAM, error, latency, logs và bảo mật.
6. **Giới hạn quyền thao tác:** người CI chỉ có quyền tạo/đọc image, tạo version/refresh của đúng group; dùng RAM role/STS khi thích hợp.
7. **Lập tiêu chí dừng:** ví dụ lỗi HTTP 5xx vượt ngưỡng, p95 latency tăng, auth/DB thất bại hoặc bất kỳ node mới không đạt health trong giới hạn.
8. **Chuẩn bị rollback:** biết image/config/template version cũ, cách quay effective source và cách refresh lại máy mới đã bị triển khai.

### 11.3 Ba kiểu drift thường gặp

| Drift | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| **Image drift** | Các node đang chạy phiên bản ứng dụng khác nhau | Đối chiếu ImageId và app build của từng instance; refresh có kiểm soát |
| **Template drift** | Default version, latest version và effective version của group khác nhau | Pin version, xuất release manifest và kiểm tra sau thay đổi |
| **Runtime drift** | Admin SSH sửa package thủ công trên một máy | Dùng golden image/automation; thay node bằng bản chuẩn |

**Không dùng tags hoặc instance name làm bằng chứng duy nhất về phiên bản**: tag có thể chỉnh sửa, còn ImageId/template version và kết quả truy vấn ứng dụng cung cấp bằng chứng tốt hơn khi kết hợp lại.

## 12. Cấu hình bảo mật của máy được Auto Scaling tạo

Tự động tạo nhiều VM có thể nhân rộng **một lỗi bảo mật** rất nhanh. Nguồn cấu hình cần kiểm tra:

- **Security group:** chỉ mở cổng cần thiết tới ALB/health source, tránh cấp SSH từ `0.0.0.0/0` vào toàn bộ node.
- **RAM instance role:** ứng dụng đọc OSS hoặc ghi logs bằng quyền ngắn hạn; không bake AccessKey dài hạn vào image/user data.
- **Metadata access:** ưu tiên phương án bảo mật metadata dùng token nếu OS/SDK/agent hỗ trợ; ngăn truy cập IMDS qua SSRF trái phép.
- **Disk encryption/KMS:** áp dụng nếu cần bảo vệ dữ liệu trên disk/snapshot; đảm bảo role tạo ECS có quyền KMS phù hợp.
- **Image provenance:** kiểm tra publisher/owner và bản vá; hạn chế quyền chia sẻ image với account khác.
- **User data:** dữ liệu khởi tạo có thể được nhìn thấy ở nhiều bề mặt quản trị; không đặt mật khẩu, token, certificate private key ở đó.
- **IAM/RAM audit:** theo dõi ai sửa source, default/effective version, scaling policy và image bằng ActionTrail.
- **Network egress:** node mới có thể cần truy cập repository/OSS/DB; định tuyến NAT/private endpoint và SG phải đúng để bootstrap không kẹt.

## 13. Availability, hiệu năng và chi phí khi chọn nguồn cấu hình

### 13.1 Vì sao scale-out vẫn có thể thất bại dù image đúng?

| Nhóm nguyên nhân | Biểu hiện | Kiểm tra |
| --- | --- | --- |
| Hết ECS inventory | Không tạo được type/zone cần thiết | Mở rộng ứng viên instance type hoặc zone theo group policy |
| Thiếu quota | Scaling activity từ chối tạo thêm VM | ECS quota, EIP, ENI, disk, API rate quota |
| Image không còn/không có quyền | Instance creation trả lỗi image | ImageId tồn tại, đúng region/account/permission |
| Image không tương thích | Boot không lên, CPU architecture khác | Image OS, x86/Arm, driver, disk type |
| Thiếu tham số template | Template tạo được nhưng scale-out lỗi | ImageId/type/SG và các field bắt buộc trong tổ hợp cuối |
| Sai mạng | Node Running nhưng không vào ALB/RDS | VPC/vSwitch, SG, route, DNS, NAT, outbound |
| RAM/KMS sai | Tạo disk hoặc đọc OSS/bootstrap lỗi | Quyền role ECS/Auto Scaling và KMS |
| Bootstrap chậm | Machine Running nhưng ALB Unhealthy | cloud-init, package registry, app logs, health grace |
| Capacity policy quá chặt | Refresh không đủ chỗ tạo trước khi xóa | Min/Max uptime, quota, stock, ALB capacity |
| Spot reclaimed | Node biến mất khi giảm/cắt công suất | Spot strategy, on-demand fallback và reserve headroom |

### 13.2 Dự toán chi phí minh họa

Với group `orders-api` có **min=2, expected=3, max=8**, giả định giá compute **0,10 USD/giờ/VM** và mỗi tháng 30 ngày:

~~~text
Chi phí compute (3 ECS chạy 720 giờ):
  3 × 720 × 0,10 = 216 USD/tháng

Nếu tăng thường trực lên 5 ECS:
  5 × 720 × 0,10 = 360 USD/tháng

Nếu instance refresh "create before release" tạm tạo thêm 2 ECS,
chạy chồng lên trong 2 giờ:
  2 × 2 × 0,10 = 0,40 USD chi phí compute bổ sung (giả định)
~~~

Các số trên **không phải giá thực của Alibaba Cloud**. Tổng chi phí còn gồm system/data disks, snapshot/custom image, public egress/EIP, ALB, NAT, CloudMonitor/SLS, OOS, KMS hoặc các dịch vụ khác; Spot có biến động giá và khả năng bị reclaim. Khi dừng/yêu cầu xóa node, phí của disk/snapshot hoặc dịch vụ tách rời vẫn có thể tiếp tục tùy cấu hình.

Đối với workload đột biến, chọn **scaling rules theo metric hoặc scheduled tasks** nhưng giữ số node tối thiểu theo SLO. Việc chỉ chọn image/config rẻ nhất trong lúc thiếu inventory có thể làm hệ thống không mở rộng kịp và gây chi phí downtime lớn hơn.

## 14. Bài thực hành tổng hợp

**Bối cảnh:** nhóm triển khai `orders-api` trên Alibaba Cloud Singapore. Có scaling group ECS với hai vSwitch ở hai zone, **min=2, expected=3, max=8**, ALB public và RDS trong VPC. Bản phát hành hiện tại dùng image **A**; nhóm đã chuẩn bị image **B** và muốn cập nhật toàn bộ node không gián đoạn quá mức.

**Phần A — Thiết kế nguồn cấu hình**

1. Vẽ sơ đồ **scaling rule → scaling group → instance configuration source → ImageId → ECS instance → ALB**.
2. Cho biết khi nào chọn scaling configuration và khi nào chọn launch template; nêu ít nhất **ba khác biệt quan trọng**.
3. Viết manifest của một release gồm **commit**, **ImageId**, **ScalingGroupId**, **source type**, **LaunchTemplateId/version** nếu có và **region**.
4. Tạo sơ đồ v1/v2/v3 của launch template: v1 → Image A; v2 → Image B; v3 dùng Image B nhưng đổi instance type. Chỉ ra **default**, **latest** và **effective** version là ba khái niệm khác nhau.

**Phần B — Thay đổi image an toàn**

5. Giải thích vì sao **Edit Image** trên scaling configuration active hoặc đổi **effective template version** chỉ làm các node scale-out mới dùng B.
6. Đề xuất kế hoạch **instance refresh** để thay ba node cũ; nêu capacity policy và kiểm tra ALB health trước khi release máy cũ.
7. So sánh với **rolling update**: máy có bị thay mới không, scaling activities có tạm suspend không và image trong launch template có tự đổi không?
8. Viết điều kiện rollback khi `/readyz` fail, HTTP 5xx tăng hoặc RDS connection pool cạn; nêu cách xác nhận trở về image A thành công.

**Phần C — Giới hạn và chi phí**

9. Giả sử image B chỉ hỗ trợ Arm nhưng scaling configuration còn chọn instance type x86, giải thích failure mode và cách sửa.
10. Giả sử zone A hết inventory, đề xuất chiến lược instance type/vSwitch để group vẫn scale-out ở zone B mà không bỏ kiểm soát RAM/SG.
11. Tính chi phí compute giả định cho expected 3 và expected 5 theo **0,10 USD/giờ**, một tháng 720 giờ. Thêm chi phí chồng 2 VM trong 2 giờ khi refresh.
12. Đề xuất dashboard theo dõi **source version, image distribution, scaling activity failures, In Service count, ALB health, app error, p95 latency và billable items**.

### Đáp án gợi ý

- **Scaling configuration** có validate bắt buộc khi tạo và có thể sửa, không có version immutable như template; **launch template** tạo version mới cho thay đổi và cần pin effective version.
- **Đổi nguồn cấu hình** không thay những VM cũ. Instance refresh **tạo VM mới rồi giải phóng VM cũ** theo capacity policy; rolling update **cập nhật VM có sẵn theo batch**.
- Với template source, **rolling update không tự cập nhật image trong launch template**; cần quản lý template version độc lập.
- **Image A/B phải tương thích kiến trúc CPU** và phải còn có quyền sử dụng trong đúng region.
- Chi phí compute giả định là **216 USD/tháng** cho 3 ECS, **360 USD/tháng** cho 5 ECS; thêm **0,40 USD** trong cửa sổ chồng tài nguyên 2 giờ, chưa tính dịch vụ khác.
- Cách chứng minh rollout xong: **mọi instance In Service** chạy ImageId/build đã phê duyệt và ALB/readiness/metrics cho kết quả đạt SLO.

## 15. Tài liệu Alibaba Cloud chính thức

Các tài liệu sau được dùng để đối chiếu tính năng đến tháng 11/2026; khi triển khai production cần kiểm tra lại giới hạn và giá theo region:

- [Auto Scaling — Instance configuration source overview](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/overview-9) — so sánh scaling configuration và launch template, tham số, billing.
- [Auto Scaling — Manage scaling configurations](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-scaling-configurations) — Active/Pending, Modify/Enable/Export/Import và giới hạn.
- [Auto Scaling — Create scaling configurations for ECS](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/create-scaling-configurations-of-the-ecs-type/) — các thông số khởi tạo ECS.
- [Auto Scaling — Use launch templates in scaling groups](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-launch-templates) — effective version, một template mỗi group, Extend Launch Template.
- [ECS — Launch template overview](https://www.alibabacloud.com/help/en/ecs/user-guide/overview-30) — version bất biến, default version, sử dụng RunInstances.
- [ECS — Create a launch template](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-launch-template) và [Manage launch template versions](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-launch-template-version) — tạo, chọn default và xóa version.
- [Auto Scaling — Update images in scaling configurations](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/update-images-in-scaling-configurations) — manual/automatic image update và phí snapshot.
- [Auto Scaling — Instance refresh](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/instance-refresh) — replacement, capacity policy, rollback.
- [Auto Scaling — Rolling update](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/rolling-update) — OOS batch update, standby, hiệu lực lên source.
- [Auto Scaling — Manage lifecycle hooks](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/manage-lifecycle-hooks) — bootstrap trước khi In Service.
- [Auto Scaling — Scaling group policies](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/scaling-policy) và [Expected number of instances](https://www.alibabacloud.com/help/en/auto-scaling/user-guide/expected-number-of-instances) — phân phối instance và target capacity.
