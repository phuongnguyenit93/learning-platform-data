# Resource Orchestration Service và vòng đời stack

> **Chương:** IaC và tự động hóa  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — tìm hiểu xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; thực hành bảo mật, khả năng mở rộng, giám sát và kiểm soát chi phí.  
> **Phạm vi:** Dùng **Resource Orchestration Service (ROS)** để định nghĩa hạ tầng bằng template, tạo và quản lý stack, thay đổi có kiểm soát, theo dõi trạng thái, khôi phục lỗi, phát hiện cấu hình sai lệch (drift), bảo vệ tài nguyên và dọn dẹp. Ví dụ dành cho môi trường thử nghiệm; cần xác nhận region, zone, quota và quyền trước khi áp dụng.

Một đội phát triển thường cần dựng cùng kiểu hạ tầng ở ba môi trường `dev`, `staging` và `prod`: VPC, vSwitch, Security Group, ECS hoặc ACK, RDS, lưu trữ OSS và monitoring. Nếu thao tác từng bước bằng console, các môi trường dễ khác nhau ngoài ý muốn, khó review thay đổi và khó biết khi nào có thể quay lại cấu hình cũ. **Infrastructure as Code (IaC)** thay những chuỗi thao tác thủ công bằng tài liệu khai báo có phiên bản.

**Alibaba Cloud Resource Orchestration Service (ROS)** là dịch vụ IaC được quản lý, sử dụng **template** để mô tả tài nguyên, thuộc tính và quan hệ phụ thuộc. ROS tạo một **stack** từ template, quản lý các tài nguyên trong stack như một đơn vị, cho phép tạo, cập nhật, kiểm tra và xóa. Ngoài ROS native templates, dịch vụ còn hỗ trợ chế độ Terraform; bài này tập trung vào **ROS template YAML** và **ROS stack lifecycle** để giữ cú pháp thống nhất.

## 1. Mục tiêu học tập và tình huống thực tế

Sau bài học, người học có thể:

1. Phân biệt `template`, `stack`, `resource`, `parameter`, `output`, `stack event`, `change set`, `stack policy` và `deletion protection`.
2. Viết một ROS template tạo VPC và vSwitch, dùng `Ref`, `Fn::GetAtt` và tham số đầu vào; hiểu thứ tự cấp phát dựa trên dependency.
3. Mô tả trạng thái stack khi tạo, cập nhật, rollback và xóa, đồng thời phân tích tại sao lỗi không phải lúc nào cũng được hoàn nguyên.
4. Xem trước update bằng change set, phân biệt sửa tại chỗ với thay thế resource và xác định tác động tới dữ liệu/kết nối.
5. Phát hiện configuration drift, dùng stack events và ActionTrail để truy vết thay đổi ngoài hệ thống.
6. Áp dụng RAM least privilege, stack policy, deletion protection, DeletionPolicy, version control và kiểm soát chi phí.
7. Hoàn thành vòng đời stack sandbox và nộp bằng chứng từ console/API, kiểm thử sau triển khai và quy trình dọn dẹp.

**Tình huống:** Ứng dụng Java `orders-api` cần VPC và vSwitch riêng theo môi trường. Khi thay đổi mạng, đội muốn thấy trước liệu ROS sẽ chỉ chỉnh một thuộc tính hay cần tạo lại vSwitch. Với production có RDS chứa dữ liệu, đội phải tránh xóa hay replace ngoài ý muốn, có lịch sử phê duyệt và runbook ứng phó khi rollback thất bại.

## 2. Từ template đến stack và resource vật lý

### 2.1. Thành phần ROS và mối quan hệ

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Template** | Khai báo trạng thái hạ tầng mong muốn bằng YAML/JSON | `network.yaml` |
| **Parameters** | Đầu vào tùy môi trường, giúp tái sử dụng template | `VpcCidrBlock`, `ZoneId`, `VpcName` |
| **Logical resource ID** | Tên tài nguyên trong template | `AppVPC`, `AppVSwitch` |
| **Physical resource ID** | ID tài nguyên thật được Alibaba Cloud tạo | `vpc-...`, `vsw-...` |
| **Stack** | Một lần triển khai template vào tài khoản/region và quản lý chung các resource | `shop-network-dev` |
| **Outputs** | Kết quả được trả về từ stack để dùng ở nơi khác | `VpcId`, `VSwitchId` |
| **Stack events** | Dòng thời gian tạo/sửa/xóa resource và lý do lỗi | Lỗi quota khi tạo một vSwitch |
| **Change set** | Bản xem trước thay đổi đề xuất trước khi thực thi | Thêm/sửa/xóa một resource |
| **Stack policy** | Quy tắc bảo vệ cập nhật resource trong stack | Chặn `Update:Delete` của VPC |
| **Deletion protection** | Cờ ngăn xóa toàn stack ngoài ý muốn | Bật ở production |
| **DeletionPolicy** | Chọn giữ hoặc xóa resource vật lý trong những tình huống xóa khỏi stack | `Retain`, `Delete` |

**Template là bản thiết kế; stack là đối tượng đang được ROS quản lý.** Một template có thể tạo nhiều stack với giá trị parameter khác nhau. Đổi tên **logical ID** của một resource có thể khiến ROS xem nó như tài nguyên cũ bị loại và tài nguyên mới được thêm. Với resource có dữ liệu hoặc phụ thuộc, điều này có thể gây tác động đáng kể.

### 2.2. ROS giải quyết phụ thuộc ra sao?

~~~mermaid
flowchart LR
    G["Git: ROS template + parameters"] --> R["Template validation / review"]
    R --> S["ROS Create Stack"]
    S --> V["AppVPC: ALIYUN::ECS::VPC"]
    V --> W["AppVSwitch: ALIYUN::ECS::VSwitch"]
    S --> E["Stack events / statuses"]
    W --> O["Outputs: VpcId, VSwitchId"]
    E --> M["CI/CD + dashboard + người vận hành"]
~~~

Khi `AppVSwitch.Properties.VpcId` tham chiếu `AppVPC` qua `Ref`, ROS nhận biết vSwitch cần VPC tồn tại trước. Thứ tự tạo tài nguyên được quyết định từ dependency; có thể dùng `DependsOn` khi cần quan hệ phụ thuộc tường minh. Khi xóa, ROS cũng phải xét tài nguyên phụ thuộc để không cố xóa VPC trong lúc vSwitch vẫn còn.

Bên cạnh dependency được mô tả, các ràng buộc thực tế vẫn tồn tại: quota, độ sẵn có theo zone, quyền RAM, CIDR overlap, tài nguyên đang được sử dụng. Template hợp lệ về cú pháp chưa bảo đảm create thành công.

## 3. Cấu trúc ROS template

Đối với ROS native template, tệp YAML/JSON sử dụng `ROSTemplateFormatVersion: '2015-09-01'` theo tài liệu hiện hành.

| Section | Mục đích |
| --- | --- |
| `ROSTemplateFormatVersion` | Phiên bản định dạng template, bắt buộc |
| `Description` | Ghi lý do, phạm vi và kiến trúc của template |
| `Metadata` | Metadata/hiển thị editor, tùy chọn |
| `Parameters` | Khai báo đầu vào, mặc định và ràng buộc |
| `Mappings` | Bảng giá trị theo khóa, ví dụ cấu hình riêng region |
| `Conditions` | Quyết định có tạo một resource/giá trị theo điều kiện |
| `Resources` | Định nghĩa resource, properties và dependencies |
| `Outputs` | Xuất dữ liệu sau khi resource được tạo |
| `Rules` | Kiểm tra điều kiện hợp lệ của tham số đầu vào |

### 3.1. ROS YAML mẫu: VPC và vSwitch

Template sau được xây theo ví dụ chính thức của ROS với resource `ALIYUN::ECS::VPC` và `ALIYUN::ECS::VSwitch`:

~~~yaml
ROSTemplateFormatVersion: '2015-09-01'

Description: >
  Sample network foundation for an Alibaba Cloud application.
  One VPC and one VSwitch in the selected zone.

Parameters:
  VpcName:
    Type: String
    Default: shop-lab-vpc

  VpcCidrBlock:
    Type: String
    Default: 10.20.0.0/16

  VSwitchName:
    Type: String
    Default: shop-lab-vswitch

  VSwitchCidrBlock:
    Type: String
    Default: 10.20.1.0/24

  ZoneId:
    Type: String
    AssociationProperty: ALIYUN::ECS::Instance::ZoneId

Resources:
  AppVPC:
    Type: ALIYUN::ECS::VPC
    Properties:
      VpcName:
        Ref: VpcName
      CidrBlock:
        Ref: VpcCidrBlock

  AppVSwitch:
    Type: ALIYUN::ECS::VSwitch
    Properties:
      VSwitchName:
        Ref: VSwitchName
      VpcId:
        Ref: AppVPC
      ZoneId:
        Ref: ZoneId
      CidrBlock:
        Ref: VSwitchCidrBlock

Outputs:
  VpcId:
    Description: ID of the created VPC.
    Value:
      Fn::GetAtt:
        - AppVPC
        - VpcId

  VSwitchId:
    Description: ID of the created VSwitch.
    Value:
      Fn::GetAtt:
        - AppVSwitch
        - VSwitchId
~~~

Phân tích:

- `VpcName`, `VpcCidrBlock`, `VSwitchName`, `VSwitchCidrBlock` và `ZoneId` là tham số của lần triển khai. Có thể tái sử dụng cùng template cho dev/staging/prod với giá trị khác.
- `Ref: VpcCidrBlock` lấy giá trị parameter; `Ref: AppVPC` lấy ID phù hợp của resource VPC vừa được tạo. Việc tham chiếu cũng hình thành dependency.
- `Fn::GetAtt` lấy thuộc tính từ resource sau khi tạo, ví dụ `VpcId` và `VSwitchId`.
- `AssociationProperty` giúp ROS console chọn ZoneId theo dịch vụ. Vùng và zone dùng trong thực hành phải được hỗ trợ.
- Cấu hình vSwitch CIDR phải nằm bên trong VPC CIDR, đồng thời không được chồng lấn với subnet không được phép. Ví dụ VPC `10.20.0.0/16` chứa vSwitch `10.20.1.0/24`.
- Tạo VPC/vSwitch chưa tạo ECS, NAT Gateway, ALB hay cơ sở dữ liệu; ứng dụng vẫn chưa có backend chỉ vì network stack thành công.

Nếu để `VpcCidrBlock=10.20.0.0/16` nhưng nhập `VSwitchCidrBlock=10.30.1.0/24`, ROS có thể thất bại ở resource vSwitch; kiểm tra bằng rule validation và kiểm tra thủ công/CI trước khi triển khai. Template trong ví dụ không tự kiểm tra tính bao hàm CIDR bằng `Rules`.

### 3.2. Quy tắc khi author template

1. Đặt **logical IDs** có ý nghĩa ổn định; không đổi tên tùy tiện vì điều đó có thể gây thay thế resource.
2. Truyền values theo parameter và giới hạn tham số bằng `AllowedValues`, `AllowedPattern` hoặc `Rules` khi phù hợp. Không hardcode credential, AccessKey, password.
3. Tài liệu loại resource chỉ rõ property nào bắt buộc, thay đổi được hoặc cần replacement. Không suy luận từ tên property.
4. Đưa `Outputs` chỉ những giá trị thực sự cần. Không dùng Outputs để công khai secret/password.
5. Chia template lớn thành nested stacks theo ownership và vòng đời, tránh một stack quá lớn khó update.
6. Version template và parameter sets trong source control, gắn commit/release với stack deployment.
7. Kiểm tra ROS template và resource properties đúng với tài khoản/region; đừng trộn cú pháp ROS native với Terraform HCL.

## 4. Vòng đời stack và các trạng thái

ROS thực hiện nhiều thao tác **bất đồng bộ**. API có thể trả StackId trước khi hoàn tất mọi resource; caller phải theo dõi trạng thái cuối và các event chi tiết.

### 4.1. Sơ đồ vòng đời

~~~mermaid
flowchart TD
    A["Template + parameters"] --> B["CREATE_IN_PROGRESS"]
    B --> C["CREATE_COMPLETE"]
    B --> D["CREATE_FAILED / CREATE_ROLLBACK_*"]
    D --> E["Điều tra resource event, tiếp tục tạo hoặc phục hồi"]
    E --> A
    C --> F["Review update / change set"]
    F --> G["UPDATE_IN_PROGRESS"]
    G --> H["UPDATE_COMPLETE"]
    G --> I["UPDATE_FAILED / ROLLBACK_*"]
    I --> J["Chẩn đoán và phục hồi"]
    J --> F
    H --> K["Detect drift + verify"]
    K --> F
    C --> L["DELETE_IN_PROGRESS"]
    H --> L
    L --> M["DELETE_COMPLETE"]
    L --> N["DELETE_FAILED"]
~~~

Đây là mô hình dạy học; đường chuyển trạng thái thực tế phụ thuộc cấu hình rollback, trạng thái trước thao tác và loại resource, có thêm các status nhập resource/kiểm tra. Đặc biệt, các trạng thái rollback **không đồng nghĩa tất cả resource đã khôi phục hoàn toàn**.

### 4.2. Bảng mã trạng thái quan trọng

| Status | Ý nghĩa | Việc cần thực hiện |
| --- | --- | --- |
| `CREATE_IN_PROGRESS` | Đang tạo stack | Theo dõi resource events, quota và permissions |
| `CREATE_COMPLETE` | Đã tạo xong theo ROS | Kiểm tra tài nguyên thật, Outputs, sức khỏe ứng dụng |
| `CREATE_FAILED` | Tạo không thành công | Đọc `StatusReason` và resource lỗi đầu tiên |
| `CREATE_ROLLBACK_IN_PROGRESS` | Đang rollback lần tạo lỗi | Kiểm tra các resource đang xóa/giữ lại |
| `CREATE_ROLLBACK_COMPLETE` | Rollback lần tạo hoàn tất | Xác minh resource `Retain` và phát sinh phí |
| `CREATE_ROLLBACK_FAILED` | Rollback tạo thất bại | Điều tra resource, quyền và dependency |
| `UPDATE_IN_PROGRESS` | Đang sửa stack | Đối chiếu với change set và resource events |
| `UPDATE_COMPLETE` | Update hoàn tất | Smoke test, đánh giá kết nối và SLO |
| `UPDATE_FAILED` | Update thất bại | Tìm nguyên nhân, kiểm tra có rollback đang diễn ra không |
| `ROLLBACK_IN_PROGRESS` | ROS đang rollback | Chờ trạng thái cuối, tránh update chồng |
| `ROLLBACK_COMPLETE` | ROS báo rollback hoàn tất | Kiểm chứng resource/data và phụ thuộc thực tế |
| `ROLLBACK_FAILED` | Rollback không thành công | Phục hồi theo runbook, không tiếp tục thao tác mù |
| `DELETE_IN_PROGRESS` | Stack đang xóa | Theo dõi resource còn bị phụ thuộc |
| `DELETE_COMPLETE` | Xóa thành công theo ROS | Kiểm tra resource Retain và hóa đơn |
| `DELETE_FAILED` | Có resource không thể xóa | Đọc events, giải quyết dependency/quyền/protection |

Các mã này được ghi trong GetStack API. Viết script kiểm tra **tập status của thao tác cụ thể**; không chỉ tìm chuỗi kết thúc bằng `COMPLETE` bởi rollback hoàn tất khác với deployment thành công.

### 4.3. Ba lớp nghiệm thu phải tách biệt

- **Stack operation:** ROS trả `CREATE_COMPLETE` hoặc `UPDATE_COMPLETE`.
- **Cloud resource:** VPC/vSwitch/ECS/ACK/RDS vật lý tồn tại và có đúng cấu hình, quyền, kết nối, backup.
- **Ứng dụng:** Health check qua ALB, readiness của Java/Spring Boot, database connectivity, logs, tracing và SLO đáp ứng yêu cầu.

Một stack complete chỉ đảm bảo ROS đã xử lý xong theo trạng thái được công bố. Nó không tự xác nhận API kinh doanh đúng, schema DB tương thích hay latency sản phẩm đạt mức mong muốn.

## 5. Create Stack an toàn

### 5.1. Checklist preflight

- Chọn đúng account, region, resource group và chủ sở hữu; kiểm tra profile/credential.
- Kiểm tra permission của RAM role dùng thực thi ROS để tạo và xóa đúng các loại resource; bảo đảm role không có quyền vượt yêu cầu.
- Kiểm tra ZoneId, CIDR, quota VPC/vSwitch, hạn mức ECS/EIP/RDS nếu template có resource tương ứng.
- Xác nhận template version và tham số, validate cú pháp, dependency, replacement risk và độ khả dụng của từng resource type.
- Xem ước tính chi phí nếu template tạo tài nguyên có phí, kèm quota/budget và thời điểm xóa môi trường thử nghiệm.
- Quyết định `Rollback on Failure`, timeout và giới hạn số resource tạo đồng thời; giá trị nên phù hợp quy mô.
- Với production, xem xét deletion protection và stack policy từ lúc tạo, cũng như backup/retention riêng cho dữ liệu.

**ROS không thu phí sử dụng riêng; bạn trả phí cho tài nguyên cloud được tạo.** Stack có ECS/RDS/EIP/NAT, log hoặc lưu trữ có thể phát sinh chi phí ngay cả khi ứng dụng chưa nhận traffic.

### 5.2. Tạo bằng ROS console

1. Mở ROS console, chọn **Stacks**, chọn đúng region.
2. Chọn **Create Stack → Use ROS** hoặc mục tương đương trong giao diện đang sử dụng.
3. Chọn ROS native template, tải/dán `network.yaml`, kiểm tra cấu trúc.
4. Đặt `Stack Name`, ví dụ `shop-network-dev`; nhập VPC/vSwitch names, CIDRs và ZoneId hợp lệ.
5. Ở **Configure Stack Settings**, chọn rollback on failure, timeout, max concurrent resources, tags, RAM role, deletion protection và stack policy nếu cần.
6. Thực hiện bước **preview resources** hoặc compliance precheck nếu được hỗ trợ và review tác động.
7. Xác nhận tạo, theo dõi tab **Stack Information**, **Events**, **Resources** và **Outputs**.
8. Kiểm tra resource vật lý trong VPC console; ghi StackId, physical IDs, template revision và thông số đầu vào.

Không nên bật production permission hoặc tạo ECS có phí chỉ để quan sát mẫu VPC/vSwitch. Có thể dùng sandbox riêng và ngân sách nhỏ.

### 5.3. Xem thông tin bằng CLI

Với Alibaba Cloud CLI đã cấu hình quyền và region, các lệnh sau chỉ đọc:

~~~bash
aliyun ros ListStacks --RegionId cn-hangzhou

# Thay YOUR_STACK_ID bằng StackId thực tế.
aliyun ros GetStack --RegionId cn-hangzhou --StackId YOUR_STACK_ID

aliyun ros ListStackEvents --RegionId cn-hangzhou --StackId YOUR_STACK_ID
~~~

Lệnh trả thông tin trạng thái và events; khi một resource lỗi, kiểm tra logical resource ID, physical resource ID (nếu đã tạo), action, `StatusReason` và timestamp. CLI/SDK có thể yêu cầu tham số tùy version hoặc profile; kiểm tra tài liệu API đúng phiên bản trước khi đưa vào CI/CD.

## 6. Update Stack và tác động thay đổi

Một lần update có thể thay đổi template, parameters, một số thiết lập stack và resources. **Không phải mọi thuộc tính đều có thể sửa tại chỗ**.

| Tác động | Ví dụ | Điều cần kiểm tra |
| --- | --- | --- |
| Add | Thêm vSwitch thứ hai | Quota, subnet, vùng, chi phí và dependency |
| Modify | Sửa một property cho phép update | Có gián đoạn traffic hoặc yêu cầu restart không? |
| Replace | Đổi property không sửa được in-place | Physical ID có thể đổi, resource cũ bị loại, rủi ro dữ liệu |
| Remove | Xóa mục khỏi `Resources` | Resource thật có thể bị xóa hoặc được giữ theo `DeletionPolicy` |

Một thay đổi một dòng YAML vẫn có thể yêu cầu replace resource. Ví dụ sửa CIDR vSwitch có thể liên quan replacement và ảnh hưởng ENI/ECS phụ thuộc. Người review phải đọc **resource type reference** và **change set** thay vì chỉ nhìn kích thước diff.

### 6.1. Change set để review trước khi thực thi

ROS **change set** cho phép xem trước danh sách resource sẽ thêm, sửa hoặc loại bỏ. ROS chưa áp dụng thay đổi cho đến khi người dùng **Execute Change Set**.

~~~mermaid
flowchart TD
    P["Pull Request: template/parameters"] --> V["Validate + cost/security review"]
    V --> C["Create Change Set"]
    C --> R["Inspect add/modify/remove/replace"]
    R --> D{"Đủ điều kiện phê duyệt?"}
    D -- "Không" --> F["Sửa template hoặc hủy change set"]
    D -- "Có" --> E["Execute Change Set"]
    E --> S["Stack events + status"]
    S --> T["Smoke tests, monitoring và đối chiếu"]
~~~

Cách thực hiện trong console:

1. Mở stack → **Change Sets** → **Create Change Set**.
2. Chọn template/parameters mới và thiết lập update: rollback on failure, timeout, RAM role, stack policy tùy cấu hình.
3. Xem kỹ danh sách thay đổi, resource bị thay thế hoặc xóa và những phụ thuộc có thể chịu ảnh hưởng.
4. Nếu chưa được phê duyệt, không execute; sửa mẫu và tạo change set phù hợp.
5. Khi được phê duyệt, execute change set rồi theo dõi stack/resource events đến trạng thái cuối.

CLI cung cấp `CreateChangeSet` và `ExecuteChangeSet`:

~~~bash
# Khung lệnh minh họa; cung cấp giá trị đã escape theo CLI/shell thực tế.
aliyun ros CreateChangeSet \
  --ChangeSetType UPDATE \
  --StackName YOUR_STACK_NAME \
  --RegionId YOUR_REGION_ID \
  --TemplateBody 'YOUR_TEMPLATE_BODY' \
  --ChangeSetName YOUR_CHANGE_SET_NAME

# Chỉ dùng sau khi xem trước thay đổi và được phép:
aliyun ros ExecuteChangeSet --ChangeSetId YOUR_CHANGE_SET_ID
~~~

**Lưu ý:** Change set là preview, không đảm bảo update thành công. Nó không chắc phát hiện hết quota thiếu, permission lỗi, giới hạn property không thể cập nhật hoặc sự cố tại dịch vụ đích. Sau khi execute, các change set khác trên cùng stack có thể bị vô hiệu/xóa; nếu update lỗi cần tạo change set mới để thử lại. API/CLI có giới hạn số change set và yêu cầu stack ở trạng thái được hỗ trợ.

### 6.2. Hợp đồng thay đổi đối với production

Mỗi lần update nên có: Git commit/tag, người review, tên stack/region, parameters thay đổi, chi tiết change set, đánh giá replace/delete, thời gian triển khai, kết quả smoke test, SLO trước/sau và runbook rollback. Pipeline không nên tự động retry update liên tục khi trạng thái `ROLLBACK_FAILED` hoặc một thao tác trước chưa kết thúc.

## 7. Failure, rollback và phục hồi

### 7.1. Khi create thất bại

ROS có tùy chọn **Rollback on Failure**. Nếu bật và tạo lỗi, ROS có thể hoàn nguyên bằng cách xóa những resource đã tạo trong lần đó theo cơ chế và chính sách liên quan; nếu tắt, stack có thể giữ trạng thái lỗi để điều tra. Trong một số điều kiện, có thể dùng **Continue to create** sau khi xử lý nguyên nhân như quota, inventory, rate limit, thanh toán hoặc permission.

Đọc events để phân loại:

| Nhóm lỗi | Dấu hiệu | Hành động gợi ý |
| --- | --- | --- |
| Template/parameter | Sai thuộc tính, CIDR không thuộc VPC, ZoneId không hợp lệ | Sửa đầu vào và validate lại |
| Resource capacity | Hết quota hoặc zone không đủ instance | Đánh giá quota/zone/công suất, không tạo lặp vô hạn |
| Identity/permission | RAM role thiếu action hoặc trust policy sai | Cấp đúng quyền tối thiểu, kiểm tra lại |
| Dependency | Không tạo/xóa được resource vì resource khác vẫn tồn tại | Xem resource graph và event |
| Provider/transient | Throttling, network, dịch vụ đích lỗi tạm thời | Retry có giới hạn theo trạng thái ROS hỗ trợ |

Sau rollback, kiểm tra **resource bị Retain hoặc xóa thất bại** còn tồn tại và phát sinh phí không. Một stack `CREATE_FAILED` không có nghĩa mọi resource được tự dọn sạch.

### 7.2. Khi update thất bại

Nếu update lỗi, ROS có thể rollback một phần/tất cả thay đổi theo cơ chế đã cấu hình, nhưng rollback **không phải phép đảo ngược dữ liệu bất biến**. Resource có thể đã bị thay physical ID; DB schema, OSS object, message queue hoặc dữ liệu ứng dụng thay đổi ngoài ROS không tự trở lại trạng thái cũ. Nếu `ROLLBACK_FAILED`, phải xử lý nguyên nhân và kiểm tra tài nguyên thực thay vì giả định ROS đã khôi phục.

**Runbook mẫu:**

1. Đóng băng pipeline/change requests trên stack đang lỗi.
2. Lưu StackId, Git commit, parameters, change set ID và timestamp để điều tra.
3. Từ `ListStackEvents`/console **Events**, tìm resource có lỗi đầu tiên, mã trạng thái và lý do.
4. Kiểm tra resource vật lý, ứng dụng `orders-api`, ALB, VPC, DB, backup; xác định dữ liệu/connection bị ảnh hưởng.
5. Nếu ROS đang rollback, theo dõi đến kết quả; nếu rollback thất bại, xử lý blocker cụ thể bằng quy trình có kiểm soát và approval khi tác động production.
6. Tạo change set/update mới khi trạng thái cho phép, có review; không chạy lại tự động bản lỗi liên tục.
7. Xác minh stack status, resource IDs, health endpoint, logs và SLO; ghi lại hậu kiểm.

**Rollback của ROS stack khác rollback của bản phát hành Java.** Ứng dụng, image container, migration DB và secret có các vòng đời và điều kiện khôi phục riêng. Cần kết hợp runbook giữa hạ tầng và triển khai ứng dụng khi thay đổi liên quan.

## 8. Bảo vệ hạ tầng: ba cơ chế khác nhau

Dễ xảy ra nhầm lẫn giữa **deletion protection**, **stack policy** và **resource DeletionPolicy**. Chúng giải quyết ba tình huống khác nhau; cần kết hợp với RAM, backup và review.

### 8.1. Deletion protection: chặn xóa toàn stack

Bật **deletion protection** để ngăn thao tác xóa stack vô tình. Khi cờ bảo vệ bật, thao tác delete stack thất bại và trạng thái stack được giữ nguyên. Nếu có nested stack, thuộc tính bảo vệ xóa được kế thừa từ stack cha; không cấu hình tùy ý trực tiếp trên từng child.

Thường nên bật trên stack production có VPC nền tảng, cơ sở dữ liệu, nhóm resource quan trọng. Tuy nhiên, **deletion protection không chặn mọi thao tác update stack**: một update được phép vẫn có thể thay resource theo template. Muốn giới hạn update, cần dùng stack policy.

### 8.2. Stack policy: bảo vệ resource khi update

**Stack policy** là tài liệu YAML/JSON định nghĩa thao tác update được phép hoặc bị từ chối trên resource. ROS cho phép một policy hiệu lực trên mỗi stack; một số luồng update hỗ trợ policy override tạm thời khi có quyền phù hợp. Khi policy được thiết lập, các cập nhật không được cho phép có thể bị chặn, và `Deny` có độ ưu tiên cao hơn `Allow`.

Ví dụ policy minh họa cho phép update thông thường nhưng chặn xóa hoặc thay thế logical resource `AppVPC`:

~~~yaml
Statement:
  - Effect: Allow
    Action: Update:*
    Principal: '*'
    Resource: '*'

  - Effect: Deny
    Action:
      - Update:Delete
      - Update:Replace
    Principal: '*'
    Resource: LogicalResourceId/AppVPC
~~~

Cần đối chiếu cú pháp/action với tài liệu ROS và kiểm thử trên sandbox trước khi áp dụng production. Policy không thay cho **RAM policy**: RAM quản lý danh tính và quyền gọi API, còn stack policy giới hạn tác động **khi ROS cập nhật resource**. Nếu resource bị sửa trực tiếp bên ngoài ROS, stack policy không phải lớp kiểm soát của cuộc gọi trực tiếp đó.

### 8.3. DeletionPolicy: giữ hoặc xóa resource khi bị loại khỏi stack

Trong `Resources`, một resource có thể khai báo `DeletionPolicy`. Ví dụ tài nguyên OSS cần giữ lại vì chứa dữ liệu phục vụ phân tích:

~~~yaml
Resources:
  ArchiveBucket:
    Type: ALIYUN::OSS::Bucket
    DeletionPolicy: Retain
    Properties:
      BucketName: example-unique-audit-archive-name
~~~

`BucketName` chỉ là ví dụ; cần tên hợp lệ và **duy nhất** trong phạm vi OSS, không triển khai trực tiếp nếu đã có bucket cùng tên. `DeletionPolicy: Retain` yêu cầu ROS giữ resource vật lý trong những tình huống loại resource/xóa stack mà policy áp dụng. Resource còn lại có thể **không còn được stack quản lý** và tiếp tục bị tính phí; phải có chủ sở hữu và chính sách vận hành/backup rõ ràng.

Theo tài liệu ROS về remove resource, `DeletionPolicy: Delete` là hành vi mặc định khi thuộc tính không được khai báo trong các trường hợp đó. Với resource có dữ liệu, luôn tra tài liệu cụ thể, backup và các cơ chế bảo vệ của dịch vụ trước khi xóa.

| Cơ chế | Phạm vi | Tác dụng chính | Không thay thế |
| --- | --- | --- | --- |
| Deletion protection | Stack | Chặn xóa toàn stack | Kiểm soát resource update |
| Stack policy | Resource trong quá trình stack update | Chặn modify/delete/replace theo rule | RAM permission, backup |
| DeletionPolicy | Resource vật lý khi bị loại/xóa theo điều kiện | Giữ lại hoặc cho phép xóa resource | Ownership của resource được giữ lại |
| RAM policy | Danh tính gọi API | Ai được thao tác ROS hoặc dịch vụ | Quyết định dữ liệu nào phải Retain |

## 9. Detect drift: khi cấu hình thật không còn khớp template

**Configuration drift** là thay đổi ngoài luồng ROS làm resource thực tế khác với bản khai báo kỳ vọng. Ví dụ một quản trị viên sửa Security Group trong console, hoặc đội vận hành thay tên/config của một resource bằng SDK mà không cập nhật template.

ROS có tính năng **Detect Stack Drift**, so sánh cấu hình thực với template đối với những resource types/properties được hỗ trợ. Kết quả tiêu biểu:

- `IN_SYNC`: resource khớp cấu hình kỳ vọng trong phạm vi đã kiểm tra.
- `MODIFIED`: thuộc tính resource khác với template.
- `DELETED`: resource có trong template nhưng resource thật đã bị xóa.
- `NOT_CHECKED`: resource chưa được kiểm tra, có thể do giới hạn tính năng/quyền/trạng thái.
- `DETECTION_IN_PROGRESS`, `DETECTION_COMPLETE`, `DETECTION_FAILED`: trạng thái của tác vụ drift detection.

Không phải mọi tài nguyên/thuộc tính được hỗ trợ. Một stack `IN_SYNC` trên tập resource được kiểm tra không chứng minh toàn bộ hạ tầng và dữ liệu ứng dụng đều không có sai lệch.

### 9.1. Quy trình xử lý drift

1. Chạy **Detect Stack Drift** trong console hoặc API `DetectStackDrift`, theo đúng điều kiện status của stack.
2. Xem resource và property drift; đối chiếu với `ActionTrail`, ticket thay đổi và sự kiện bảo mật.
3. Xác định thay đổi có được phê duyệt hay do thao tác ngoài quy trình.
4. Nếu thay đổi hợp lệ, sửa template/parameters trong Git để phản ánh trạng thái mong muốn mới, sau đó review.
5. Nếu thay đổi không hợp lệ, lập change set để khôi phục theo template khi an toàn; đánh giá replacement/impact dữ liệu trước khi execute.
6. Chạy lại drift detection nếu resource hỗ trợ, kiểm tra application smoke tests và lưu bằng chứng.

**Không chọn update stack ngay khi thấy drift.** Việc đồng bộ sai cách có thể khiến ROS thay resource vật lý hoặc xóa cấu hình đang được dùng. Với thay đổi bảo mật khẩn cấp, phải bảo toàn sự an toàn hiện tại, sau đó cập nhật source of truth qua quy trình có giám sát.

## 10. Tái sử dụng template bằng nested stacks và stack groups

### 10.1. Nested stack theo thành phần hệ thống

Khi template đã lớn, tách các phần có vòng đời khác nhau thành **nested stacks**. ROS sử dụng resource `ALIYUN::ROS::Stack` để tạo stack con trong stack cha.

~~~text
shop-platform-root
  |- network-stack        : VPC, vSwitch, routes
  |- security-stack       : RAM roles, Security Group
  |- compute-stack        : ECS, ACK
  |- data-stack           : RDS, OSS
  |- observability-stack  : monitoring and logs
~~~

Sơ đồ trên diễn tả tổ chức logic, không phải template có thể chạy trực tiếp. Parent truyền parameter xuống child và lấy output để liên kết tài nguyên; có thao tác update phải khởi phát từ root stack. Chọn boundary theo quyền, blast radius và tốc độ thay đổi, tránh mọi lần sửa ứng dụng phải cập nhật cả lớp nền tảng có dữ liệu.

### 10.2. Stack groups cho nhiều account/region

Một **stack group** có thể triển khai cùng mẫu vào nhiều Alibaba Cloud accounts và regions. Mỗi cặp account/region có một **stack instance** đại diện cho deployment, với các trạng thái như `CURRENT` hoặc `OUTDATED`. ROS hỗ trợ mô hình self-managed permissions và service-managed permissions, tùy kiến trúc Resource Directory và quyền cần thiết.

Một use case là áp dụng cấu hình logging hoặc network baseline thống nhất cho các account của dev/staging/prod. Khi update, cần đặt giới hạn đồng thời, fault tolerance và kiểm soát thứ tự region để không thay đổi tất cả môi trường quan trọng cùng lúc.

**Nested stack** là cách chia nhỏ **một deployment**, còn **stack group** phân phối mẫu deployment qua **nhiều phạm vi account/region**. Hai cơ chế có thể kết hợp nhưng phải tính tới ranh giới quyền và ownership.

## 11. Đưa ROS vào CI/CD và quản lý thay đổi

Stack không nên được triển khai từ một tệp không kiểm soát. Tách **source of truth** (Git), **điều kiện phê duyệt** (review/policy) và **trạng thái thực** (ROS + tài nguyên cloud).

### 11.1. Quy trình đề xuất

~~~mermaid
flowchart LR
    D["Developer sửa template + parameters"] --> PR["Pull Request"]
    PR --> CI["Lint/validate + secret scan + policy check"]
    CI --> ES["Estimate cost + Create Change Set"]
    ES --> RV["Review add/modify/remove/replace"]
    RV --> AP["Approval theo môi trường"]
    AP --> EX["Execute ROS operation"]
    EX --> ST["Status + Stack Events"]
    ST --> QA["Smoke tests + monitoring"]
    QA --> DR["Drift check + audit"]
~~~

Với production, cấu trúc thư mục mã nguồn tham khảo:

~~~text
infrastructure/
  ros/
    templates/
      network.yaml
      compute.yaml
      data.yaml
    environments/
      dev.parameters.example.yaml
      staging.parameters.example.yaml
      prod.parameters.example.yaml
    policies/
      production-stack-policy.yaml
    runbooks/
      rollback.md
      drift-remediation.md
~~~

Đây chỉ là cấu trúc quản lý mã đề xuất, **không phải tệp do ROS tự tạo**. Không commit API keys, mật khẩu DB, token hoặc thông tin nhạy cảm vào repository/template/parameters. Dùng RAM role, secret management và kiểm soát quyền đọc tham số.

### 11.2. Ma trận vận hành theo môi trường

| Chủ đề | Dev | Staging | Production |
| --- | --- | --- | --- |
| Stack ownership | Developer/team | Platform + service owner | Platform/SRE + người phê duyệt |
| Create/delete | Tự phục vụ trong quota và budget | Theo pipeline | Theo change window và review |
| Change set | Khuyến khích | Bắt buộc cho update ảnh hưởng | Bắt buộc theo policy nội bộ |
| Stack policy | Tối thiểu | Bảo vệ resource dữ liệu | Bảo vệ tài nguyên trọng yếu |
| Deletion protection | Theo nhu cầu | Theo loại resource | Bật cho stack quan trọng |
| Permission | RAM role sandbox | RAM role có phạm vi | Least privilege và separation of duties |
| Monitoring | Basic events và cost | Thêm synthetic tests | Alert/SLO, backup, audit và billing |
| Cleanup | TTL cho môi trường demo | Release cleanup | Theo phê duyệt và data retention |

Các ô trong bảng là **khuyến nghị quản trị**, không phải mặc định được ROS áp đặt.

### 11.3. RAM role, secrets, templates và audit

- ROS có thể dùng RAM role được chỉ định để thực thi thao tác trên resource; cần quyền tối thiểu theo resource types, đồng thời giới hạn ai được truyền/chọn role đó.
- Phân biệt quyền **xem stack/preview**, quyền **tạo change set**, **execute/update**, **delete** và **set stack policy/deletion protection**.
- Đặt tags như `environment`, `owner`, `cost-center` và `application` khi resource hỗ trợ, giúp xác định chi phí/tài nguyên còn sót.
- Dùng **ActionTrail** cho lịch sử thao tác quản trị được ghi nhận, đồng thời dùng ROS **Stack Events** để hiểu tiến trình resource bên trong thao tác.
- Không để thay đổi thủ công ở production kéo dài mà không được ghi vào Git; đây là nguyên nhân chính tạo drift và làm update sau khó dự đoán.
- Dùng backup/PITR/OSS versioning hoặc chính sách dữ liệu của sản phẩm đích cho các thành phần stateful; ROS template không tự là bản sao lưu.

## 12. Quan sát, tính phí và các vấn đề vận hành

Theo tài liệu ROS về billing, **bản thân ROS miễn phí sử dụng**. Các tài nguyên được tạo bằng ROS như ECS, RDS, EIP, NAT Gateway, OSS hoặc phần mềm/dịch vụ liên quan có thể tạo phí theo phương thức riêng. Giá ước tính trong ROS là tham khảo, số thực trả theo hóa đơn dịch vụ.

| Lớp | Câu hỏi vận hành | Bằng chứng/công cụ |
| --- | --- | --- |
| Stack operation | Đang create/update/delete hay failed? | `GetStack`, `ListStackEvents`, ROS console |
| Resource capacity | Có quota và khả năng cung cấp ở zone? | Service quota, resource API/status |
| Chi phí | Có tài nguyên Retain hoặc `DELETE_FAILED` chưa dọn? | Billing/Expenses and Costs, resource tags |
| Availability | ECS/RDS/ACK/ALB hoạt động đúng? | CloudMonitor, ARMS, SLS, health endpoint |
| Security | RAM role/quyền/logging và network policy đúng? | RAM, Cloud Config, ActionTrail |
| State drift | Có manual change làm lệch cấu hình? | ROS drift detection, compare template |
| Data safety | Backup và recovery có đủ trước update? | RDS PITR, OSS retention/versioning, runbook |

**Resource leak** thường xảy ra khi stack rollback không xóa được hoặc resource có `DeletionPolicy: Retain`. Sau khi thử nghiệm, phải kiểm tra bằng resource console và billing, không chỉ dựa vào việc stack đã biến mất khỏi danh sách.

Mỗi stack nên có owner, commit template, danh sách resource, quy trình update/rollback và alert cho trạng thái thất bại. Một stack `UPDATE_COMPLETE` không đủ chứng minh ứng dụng khỏe, vì vậy cần smoke test hoặc synthetic check sau thay đổi.

## 13. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Template validation lỗi | Sai YAML, resource type/property không hỗ trợ | Kiểm tra cú pháp và ROS resource reference |
| `CREATE_FAILED` ở vSwitch | CIDR nằm ngoài VPC, ZoneId sai | Xem parameter, sự kiện resource và vùng |
| `CREATE_FAILED` vì quota | Hết VPC/ECS/EIP/quota khác | Kiểm tra hạn mức, tài nguyên còn lại |
| `CREATE_FAILED` do authorization | RAM role thiếu quyền hoặc trust policy sai | Chỉ bổ sung quyền cần thiết rồi retry hợp lệ |
| `UPDATE_FAILED` vì stack policy | Resource thuộc vùng bảo vệ cập nhật | Review policy, cân nhắc temporary override có phê duyệt |
| Property cần replacement | Thuộc tính không thể sửa in-place | Xem change set, chuẩn bị cutover và bảo toàn dữ liệu |
| `ROLLBACK_FAILED` | Dependency, quota, resource data hoặc permission | Tìm resource lỗi, xử lý cụ thể, không tiếp tục update mù |
| `DELETE_FAILED` | Resource không xóa được hoặc dependency còn tồn tại | Xem events, quyền, data retention, chỉnh runbook |
| Template và thực tế khác | Manual edit/out-of-band change | Detect drift, tra ActionTrail, quyết định remediation |
| Stack đã xóa nhưng còn chi phí | Resource Retain/DELETE_FAILED | Liệt kê resource thật, có owner và cleanup theo phê duyệt |
| Không thấy stack | Nhầm region/account/permission | Kiểm tra profile, RegionId và RAM |
| Stack instance group `OUTDATED` | Deploy một account/region chưa thành công | Xem operation, quyền và lỗi tại stack đích |

**Cách đọc sự cố:** Trong tab Events, tìm resource đầu tiên báo lỗi, logical ID, thao tác đang thực thi, mã `StatusReason` và API dịch vụ đích. Xem cấu hình thực nếu resource đã được tạo, kiểm tra dependency và trạng thái dịch vụ thay vì chỉ đọc thông điệp tổng hợp của stack.

## 14. Bài thực hành trọn vòng đời: Network Stack

**Mục tiêu:** Tạo VPC và vSwitch trong môi trường sandbox, có mã nguồn, change set, kiểm tra trạng thái và dọn tài nguyên. Chỉ thao tác tài nguyên được phép và tránh dùng production. Nếu không có tài khoản thử nghiệm, có thể mô phỏng bước vận hành trên giấy, ghi rõ phần chưa được kiểm chứng.

### 14.1. Chuẩn bị

1. Lưu ROS template mục 3.1 dưới tên `network.yaml` trong repository có version.
2. Chọn region/zone thật và CIDR không xung đột với VPC đã có kết nối; kiểm tra quota.
3. Đặt Stack Name `shop-network-dev`, tag owner/environment và cấu hình RAM role phù hợp.
4. Chốt chính sách `Rollback on Failure`, timeout, thời gian sử dụng demo và tiêu chí dọn tài nguyên.
5. Lưu lại template commit và bảng tham số trước khi tạo stack.

### 14.2. Thí nghiệm A — Create và xem Outputs

- Tạo stack qua ROS console; ghi timeline `CREATE_IN_PROGRESS` đến `CREATE_COMPLETE`.
- Mở `Resources`, đối chiếu logical IDs `AppVPC`/`AppVSwitch` với physical IDs.
- Mở `Outputs`, ghi lại `VpcId`, `VSwitchId`; xác minh vSwitch nằm trong VPC và zone đúng.
- Nếu có lỗi, chụp resource events, xác định nguyên nhân và ghi cách khắc phục.

### 14.3. Thí nghiệm B — Change set và update

- Thay đổi một thuộc tính **có thể update an toàn** theo tài liệu resource, ví dụ tên hiển thị vSwitch nếu được hỗ trợ; ghi Git diff.
- Tạo change set, review resource bị Add/Modify/Remove và nguy cơ Replace.
- Nếu phát hiện Replace hoặc tác động không mong muốn, hủy change set và sửa phương án.
- Chỉ sau khi được phép, execute change set. Theo dõi `UPDATE_COMPLETE`, kiểm tra Outputs và resource thật.

### 14.4. Thí nghiệm C — Failure và rollback có kiểm soát

- Với một **stack sandbox riêng**, thử tham số vSwitch CIDR không thuộc VPC hoặc dùng dữ liệu lỗi giả để phân tích stack events.
- Ghi dự đoán về `CREATE_FAILED`, tùy chọn rollback và khả năng `Continue to create`.
- Không cố tình tạo lỗi trên stack production hoặc resource có dữ liệu quan trọng.
- Nếu không thực thi, nộp runbook mô phỏng thay vì khẳng định rollback đã được kiểm chứng.

### 14.5. Thí nghiệm D — Drift detection

- Chạy drift detection để xác định resource nào được hỗ trợ và kết quả `IN_SYNC`/`NOT_CHECKED`.
- Nếu được phép, thực hiện một thay đổi nhỏ **trên property hỗ trợ drift** trong sandbox, rồi chạy lại.
- Ghi bằng chứng khác biệt, quyết định sửa source template hay khôi phục resource.
- Chạy lại check sau remediation nếu có, đối chiếu resource state và code review.

### 14.6. Thí nghiệm E — Bảo vệ và dọn dẹp

- Bật deletion protection ở stack lab và mô tả điều kiện khiến lệnh delete thất bại.
- Phân biệt với stack policy và DeletionPolicy thông qua một bảng so sánh do người học viết.
- Kiểm tra nguồn dữ liệu, resource dependency và approval; khi an toàn, tắt bảo vệ phù hợp và xóa stack thử nghiệm.
- Đối chiếu `DELETE_COMPLETE`, xem có resource nào được Retain hoặc tiếp tục bị tính phí.

### 14.7. Tiêu chí nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Template ROS hợp lệ | `network.yaml`, Parameters, Resources, Outputs và version |
| Create thành công | Stack status và physical IDs của VPC/vSwitch |
| Dependency đúng | VSwitch tham chiếu VPC, thông tin mạng hợp lệ |
| Change set có review | Bảng add/modify/remove/replace và quyết định execute/hủy |
| Update có kiểm chứng | Stack events, resource thực và smoke test |
| Xử lý failure | Runbook với nguyên nhân, trạng thái và kết quả thực/mô phỏng |
| Drift detection | Trạng thái/giới hạn hỗ trợ và kế hoạch remediation |
| Bảo vệ resource | Phân biệt deletion protection, stack policy, resource DeletionPolicy |
| Cleanup và phí | Không còn resource không chủ sở hữu hoặc có kế hoạch quản lý Retain |

**Câu hỏi tự kiểm tra:** Vì sao `CREATE_COMPLETE` chưa chứng minh API Java hoạt động? Khi thay logical ID của vSwitch, tại sao có thể tạo resource mới? Change set có bảo đảm update không lỗi quota không? Khi nào dùng `Retain` và ai chịu trách nhiệm resource giữ lại? Vì sao drift detection không kiểm tra được mọi tài nguyên trong stack?

## 15. Những lỗi thiết kế phổ biến

1. **Không version template và parameter:** Không truy được môi trường đang chạy revision nào.
2. **Đổi logical resource ID tùy tiện:** Có thể tạo/xóa vật lý khác kỳ vọng.
3. **Nhầm cập nhật tại chỗ với replacement:** Một property thay đổi nhỏ vẫn có thể gây gián đoạn.
4. **Cho rằng change set bảo đảm an toàn tuyệt đối:** Vẫn có thể lỗi permission, quota, service hoặc business impact.
5. **Dùng quyền quá rộng cho ROS:** Template hoặc pipeline lỗi có thể thay tài nguyên ngoài phạm vi.
6. **Nhầm stack policy với RAM policy:** Hai lớp kiểm soát khác nhau.
7. **Không bật bảo vệ production:** Delete hoặc update có thể gây mất resource quan trọng.
8. **Cho rằng rollback khôi phục toàn bộ dữ liệu:** ROS không tự hoàn nguyên DB/schema hoặc tác vụ bên ngoài stack.
9. **Sửa resource trực tiếp trong console nhưng bỏ quên IaC:** Gây drift và kết quả lần update sau khó dự đoán.
10. **Không kiểm tra resource còn sót:** `Retain` và `DELETE_FAILED` vẫn có thể phát sinh chi phí.
11. **Coi stack status là health của ứng dụng:** Không có kiểm tra ALB, ACK, DB và SLO.
12. **Tập trung quá nhiều resource vào một stack:** Khó phân quyền và tăng phạm vi tác động khi thay đổi.
13. **Tự động retry khi `ROLLBACK_FAILED`:** Có nguy cơ chồng thao tác làm tình trạng thêm khó hiểu.
14. **Nhầm ROS YAML và Terraform HCL:** Sai cú pháp, không chạy ở đúng loại template.
15. **Coi drift check là audit hoàn chỉnh:** Chỉ những resource/thuộc tính được hỗ trợ được so sánh.

## 16. Tài liệu Alibaba Cloud tham khảo

Các tài liệu dưới đây dùng để đối chiếu cấu hình ROS, status và thao tác quản trị; kiểm tra region, console version và resource type trước khi triển khai thực:

- [ROS — What is Resource Orchestration Service](https://www.alibabacloud.com/help/en/ros/product-overview/what-is-ros): giới thiệu ROS, template/stack và Terraform.
- [ROS — Template structure](https://www.alibabacloud.com/help/en/ros/user-guide/template-structure): các section ROS template.
- [ROS — Get started with template content](https://www.alibabacloud.com/help/en/ros/template-writing-quick-start): template VPC/vSwitch, `Ref` và `Fn::GetAtt`.
- [ROS — Fundamental stack operations](https://www.alibabacloud.com/help/en/ros/user-guide/overview-7): tạo, cập nhật, xóa, clone và bảo vệ.
- [ROS — Create a stack](https://www.alibabacloud.com/help/en/ros/user-guide/create-a-stack-1): rollback on failure, timeout và stack settings.
- [ROS — Update a stack](https://www.alibabacloud.com/help/en/ros/user-guide/update-a-stack): thao tác cập nhật và các status hỗ trợ.
- [ROS — Change sets](https://www.alibabacloud.com/help/en/ros/user-guide/change-set-management/): tạo và xem trước thay đổi.
- [ROS — Execute a change set](https://www.alibabacloud.com/help/en/ros/user-guide/execute-a-change-set): thực thi change set và giới hạn.
- [ROS — Stack policies](https://www.alibabacloud.com/help/en/ros/user-guide/stack-policies): rule bảo vệ resource khi cập nhật.
- [ROS — Enable deletion protection](https://www.alibabacloud.com/help/en/ros/user-guide/enable-deletion-protection): bảo vệ xóa stack.
- [ROS — Remove a resource from a stack](https://www.alibabacloud.com/help/en/ros/user-guide/remove-a-resource-from-a-stack): `DeletionPolicy: Delete` và `Retain`.
- [ROS — Detect drift on a stack](https://www.alibabacloud.com/help/en/ros/user-guide/detect-drift-on-a-stack): drift detection và phạm vi hỗ trợ.
- [ROS — Drift detection status codes](https://www.alibabacloud.com/help/en/ros/user-guide/drift-detection-status-codes): trạng thái drift.
- [ROS — Use nested stacks](https://www.alibabacloud.com/help/en/ros/user-guide/use-nested-stacks): parent/child và tái sử dụng.
- [ROS — Stack groups overview](https://www.alibabacloud.com/help/en/ros/user-guide/overview-5): account/region và stack instances.
- [ROS — GetStack API](https://www.alibabacloud.com/help/en/ros/developer-reference/api-ros-2019-09-10-getstack): định nghĩa các stack status.
- [ROS — Billing](https://www.alibabacloud.com/help/en/ros/product-overview/billing-overview): phí của tài nguyên do stack tạo.
