# Dọn môi trường thử nghiệm theo tag và kiểm tra phụ thuộc

## 1. Vì sao dọn môi trường thử nghiệm là một bài toán hạ tầng?

Trong module **CLOUD_PROVIDERS_ALIBABA**, người học sử dụng tài khoản, RAM, VPC, ECS, OSS, RDS, container, serverless và các dịch vụ sự kiện của Alibaba Cloud để xây dựng ứng dụng. Các bài thực hành và pipeline CI/CD có thể tạo ra hàng chục tài nguyên chỉ dùng trong vài giờ hoặc vài ngày: ECS, disk, EIP, NAT Gateway, load balancer, ACK, RDS, bucket OSS, log, snapshot và thành phần mạng. Nếu những tài nguyên này bị bỏ quên, chi phí vẫn phát sinh dù ứng dụng đã ngừng chạy.

**Dọn môi trường thử nghiệm theo tag** là quy trình tìm những tài nguyên được xác nhận thuộc một phiên thử nghiệm, phân tích các phụ thuộc, xác định phạm vi dữ liệu cần giữ, rồi xóa hoặc giải phóng theo một kế hoạch có thể kiểm tra. Tag giúp tìm và phân loại tài nguyên, nhưng **tag không đủ để chứng minh một tài nguyên có thể xóa an toàn**. VPC dùng chung, backup có giá trị, bucket có dữ liệu cần lưu hoặc một tài nguyên chưa được gắn tag có thể khiến thao tác xóa sai phạm vi.

Bài thuộc chương **IaC và tự động hóa**, với các mục tiêu:

- Thiết kế **hợp đồng tag** cho môi trường tạm, phân biệt tài nguyên thuộc riêng phiên thử nghiệm và tài nguyên được chia sẻ.
- Kiểm kê theo **account, region, loại tài nguyên, resource ID**, kết hợp Resource Center, Tag API và API của từng dịch vụ.
- Xây dựng **đồ thị phụ thuộc** để biết thành phần nào cần gỡ trước, thành phần nào phải giữ lại.
- Thiết kế cơ chế **dry-run, bản kê đóng băng, duyệt kế hoạch và kiểm tra lại trước khi xóa**.
- Thực hiện cleanup có kiểm soát đối với ECS, ACK, OSS, RDS, VPC/vSwitch, NAT, EIP, load balancer và tài nguyên còn lại.
- Theo dõi tài nguyên và chi phí sau khi xóa, xử lý trường hợp xóa dở hoặc còn phát sinh phí.

Trong suốt bài, những tên account, region, tag và tài nguyên đều là **ví dụ giả định**. Không dùng trực tiếp danh sách ví dụ để xóa tài nguyên trong tài khoản thật.

## 2. Định nghĩa phạm vi: tài nguyên nào thực sự thuộc phiên thử nghiệm?

### 2.1. Tag phải mô tả mục đích và vòng đời

Giả sử đội phát triển tạo môi trường kiểm thử tạm cho nhánh Java/Spring Boot. Mỗi lần dựng môi trường có một **environment ID** không trùng nhau, chẳng hạn `pr-248-20261129`. Bộ tag có thể được quy ước như sau:

| Tag | Giá trị ví dụ | Ý nghĩa khi cleanup |
| --- | --- | --- |
| `environment` | `sandbox` | Chỉ rõ môi trường tạm, phân biệt `production` |
| `cleanup-batch` | `pr-248-20261129` | Định danh **duy nhất** của đợt tạo môi trường |
| `owner` | `team-platform` | Nhóm xác nhận tài nguyên còn cần thiết hay không |
| `managed-by` | `terraform`, `ros`, `manual` | Chỉ ra hệ thống gốc có quyền quản lý vòng đời |
| `expires-at` | `2026-12-01T12:00:00Z` | Thời điểm sớm nhất được xem xét cleanup; phải xác minh thời gian UTC |
| `data-class` | `synthetic` | Phân biệt dữ liệu giả lập với dữ liệu có yêu cầu lưu giữ |
| `cleanup-policy` | `review-required` | Ghi cách xử lý đã thống nhất, không tự biến thành quyền xóa |
| `protect` | `true` | Chặn thao tác xóa tự động dù các tag khác khớp |

Quy ước trên do **đội triển khai định nghĩa**, không phải tag hệ thống mặc định Alibaba Cloud. Tên tag và giá trị là chuỗi **phân biệt chữ hoa/thường**; ví dụ `Sandbox` khác `sandbox`. Tag cũng có thể bị sửa hoặc xóa, vì vậy cần kết hợp quyền RAM, tag policy, audit và kiểm tra chủ sở hữu.

Không chọn tài nguyên bằng điều kiện quá rộng như **chỉ có `environment=sandbox`** hoặc “tên có chứa test”. Điều kiện chọn phải đồng thời ràng buộc **account cho phép, region cho phép, cleanup-batch chính xác, owner, thời điểm hết hạn và trạng thái bảo vệ**.

### 2.2. Phân biệt phạm vi sở hữu và phụ thuộc

Một môi trường tạm thường sử dụng tài nguyên chung:

| Tài nguyên | Thuộc môi trường thử? | Hướng xử lý |
| --- | --- | --- |
| ECS tạo riêng cho phiên `pr-248` | Có, nếu ID/account/tag được xác minh | Ứng viên xóa sau khi kiểm tra disk, snapshot, EIP và dependency |
| RDS dữ liệu giả lập tạo riêng | Có, nhưng có dữ liệu | Kiểm tra backup, replica, retention và xác nhận dữ liệu không cần giữ |
| OSS bucket chứa file thử nghiệm | Có thể | Kiểm tra versioning, multipart uploads, WORM và dữ liệu ngoài scope |
| VPC chung của phòng lab | Không | **Giữ lại** dù ECS bên trong có tag của phiên thử |
| vSwitch riêng nằm trong VPC chung | Có thể | Chỉ xóa sau khi chắc chắn không còn ENI, ECS, RDS, NAT hoặc tài nguyên khác tham chiếu |
| EIP do phiên thử mua riêng | Có thể | Kiểm tra đang gắn với NAT/ALB/ECS nào, gỡ liên kết trước khi release |
| RAM role dùng cho nhiều pipeline | Không | Không xóa chỉ vì một pipeline có tag trùng |
| Logstore, snapshot, backup giữ để điều tra | Có thể được sinh từ phiên thử, nhưng cần lưu | Gắn `protect=true` hoặc đưa vào kế hoạch giữ có owner/retention |

**Nguyên tắc sở hữu:** một tài nguyên sử dụng **phụ thuộc của môi trường thử** không đương nhiên được phép xóa phụ thuộc đó. Ví dụ, xóa ECS dùng chung VPC không cho phép xóa luôn VPC. Ngược lại, một phụ thuộc do môi trường thử sở hữu có thể bị sử dụng bởi hệ thống ngoài phạm vi; lúc đó phải dừng và điều tra.

### 2.3. Điều kiện đủ để một tài nguyên là ứng viên

Một tài nguyên chỉ được đưa vào **bản kê ứng viên**, chưa phải lệnh xóa, khi đáp ứng:

1. `accountId` khớp allowlist và `regionId` thuộc danh sách được duyệt.
2. `cleanup-batch` trùng chính xác phiên thử và `environment` thuộc tập môi trường được phép.
3. `owner` đã xác nhận không còn nhu cầu sử dụng; `expires-at` đã qua và được phân tích theo UTC.
4. Không có `protect=true`, legal hold, chính sách lưu giữ, cảnh báo sản xuất hoặc yếu tố tương đương.
5. Đã biết **ai tạo, ai đang dùng, ai đang tham chiếu**, và cách trả lại trạng thái trong trường hợp cần phục hồi.
6. Những thao tác có thể tác động dây chuyền đã được xem xét riêng ở cấp dịch vụ.

Thiếu tag, thiếu thông tin hoặc có kết quả mâu thuẫn phải được đánh dấu **REVIEW/BLOCKED**, không mặc định là có thể xóa.

## 3. Kiểm kê tài nguyên trên Alibaba Cloud

### 3.1. Kiểm tra danh tính và vùng tìm kiếm

Trước khi thu thập hay thay đổi tài nguyên, xác nhận profile CLI đúng với account được phép:

~~~bash
# Các lệnh minh họa chỉ đọc. Thay profile bằng profile thực được cấp.
aliyun configure list
aliyun configure get --profile lab-readonly profile mode region
aliyun sts get-caller-identity --profile lab-readonly
~~~

Từ kết quả STS, đối chiếu **AccountId và Arn/role** với bản kê tài khoản của đội vận hành. Không dựa vào tên profile `lab-readonly` để kết luận quyền thực tế. Nếu môi trường dùng nhiều region hoặc nhiều account, lặp lại bước xác minh theo từng **đường credential** tương ứng.

### 3.2. Resource Center và Tag API dùng để làm gì?

**Resource Center** cung cấp giao diện tra cứu tài nguyên trên nhiều sản phẩm và region; có thể lọc theo **tag, region, loại tài nguyên, resource group và resource ID**, rồi xuất CSV để xem xét. Theo tài liệu hiện hành, Resource Center **không trực tiếp release hoặc delete tài nguyên**. Công việc xóa phải thực hiện trong dịch vụ tương ứng hoặc thông qua công cụ IaC sở hữu tài nguyên.

Đối với tự động hóa:

- **Resource Center `SearchResources`:** tìm tài nguyên trong account hiện tại được cấp quyền, lọc theo `Tag`, `RegionId`, `ResourceType` và một số điều kiện khác. Bộ lọc `Tag` của API nhận **chuỗi JSON**, ví dụ `{"key":"cleanup-batch","value":"pr-248-20261129"}` với `MatchType=Contains` theo đặc tả API. Kết quả có phân trang `NextToken`; mặc định chỉ trả tối đa **20 bản ghi** nếu không điều chỉnh `MaxResults`.
- **Tag API `ListTagResources`:** tra các tài nguyên gắn tag trên những dịch vụ được hỗ trợ, có phân trang và yêu cầu region theo loại tài nguyên. Thường cần xử lý nhiều region và resource type.
- **API từng dịch vụ:** `DescribeInstances` (ECS), API của RDS, OSS, VPC, ACK, Load Balancer… dùng để lấy trạng thái và **phụ thuộc thực tế**, kể cả tài nguyên không được tổng hợp đầy đủ bởi lớp tra cứu tập trung.

Resource Center và Tag API **chỉ thấy phạm vi được quyền truy cập và những loại tài nguyên được hỗ trợ**. Không được suy rằng kết quả trống có nghĩa tài khoản hết tài nguyên. Cần kiểm tra account/region, quyền RAM, phân trang, phạm vi loại tài nguyên và danh sách còn tính phí.

### 3.3. Mẫu truy vấn read-only và lưu bằng chứng

Ví dụ đọc ECS ở một region; trên CLI mới hoặc plugin có thể khác tên tham số nên phải xem `--help` của phiên bản đang chạy:

~~~bash
# Kiểm tra cú pháp mà chưa thay đổi resource.
aliyun ecs DescribeInstances --help

# Lấy danh sách ECS qua API truyền thống.
aliyun ecs DescribeInstances \
  --RegionId cn-hangzhou \
  --profile lab-readonly
~~~

Trong script kiểm kê có thể gọi `SearchResources` theo API/SDK chính thức và lưu kết quả đã phân trang. Với mỗi resource, cần ghi tối thiểu:

~~~json
{
  "inventoryVersion": 1,
  "batchId": "pr-248-20261129",
  "observedAt": "2026-12-02T09:00:00Z",
  "accountId": "1111222233334444",
  "regionId": "cn-hangzhou",
  "resourceType": "ALIYUN::ECS::Instance",
  "resourceId": "i-example-a",
  "resourceGroupId": "rg-example",
  "tags": {
    "environment": "sandbox",
    "cleanup-batch": "pr-248-20261129",
    "owner": "team-platform",
    "expires-at": "2026-12-01T12:00:00Z"
  },
  "lifecycleOwner": "terraform",
  "dependencies": ["vsw-shared-1", "sg-sandbox-1"],
  "externalDependents": [],
  "billingModel": "pay-as-you-go",
  "backupDecision": "review-required",
  "candidateDecision": "REVIEW"
}
~~~

Mọi ID ở đây là **ID ví dụ**, không dùng như ID thật. Bản kê phải có **thời điểm quan sát**, vì phụ thuộc có thể thay đổi sau khi quét. Phải giữ cả kết quả gốc, phương thức truy vấn, số trang và `NextToken` đã xử lý để có thể kiểm toán tính đầy đủ.

### 3.4. Những lớp dễ bị bỏ sót

- **Tài nguyên không tag:** cloud disk sinh từ node, ENI, IP, endpoint, snapshot, backup, log và sản phẩm không hỗ trợ tag tương ứng.
- **Nhiều region/account:** Resource Center trong một account chưa chắc đang bật tính năng xem đa account; chính sách IAM có thể giới hạn dữ liệu.
- **Tài nguyên con được tạo tự động:** ACK sinh node, load balancer và storage; Auto Scaling sinh ECS; ROS/Terraform sở hữu tài nguyên qua state/template.
- **Tài nguyên có phí dù compute đã dừng:** EIP, disk, snapshot, NAT, ALB/CLB, storage OSS, backup RDS, log retention.
- **Tài nguyên toàn cục:** IAM/RAM, DNS hoặc các thành phần không nên gắn cứng vào một region để quyết định xóa.

Kiểm kê cần ghép **resource list + quan hệ tham chiếu + dữ liệu tính phí**, không chỉ dùng một API tìm tag.

## 4. Đồ thị phụ thuộc: biết xóa cái gì trước

### 4.1. Ý nghĩa của dependency

Một tài nguyên **A phụ thuộc B** nếu A cần B để tồn tại hoặc vận hành: một ECS dùng vSwitch, một workload ACK tạo Load Balancer, một NAT gateway sử dụng EIP. Để xóa cả A và B, thông thường phải **gỡ/xóa A trước B**, đồng thời kiểm tra mọi **tham chiếu từ ngoài phạm vi** trỏ đến B.

~~~mermaid
flowchart TB
  DNS["DNS / consumer bên ngoài<br/>(nếu có: ngoài scope)"]
  SVC["Ingress/Service Kubernetes"]
  LB["ALB / CLB của lab"]
  ACK["ACK cluster & node pool"]
  ECS["ECS / ECI test"]
  RDS["RDS test"]
  NAT["NAT Gateway test"]
  EIP["EIP của NAT"]
  DISK["Cloud disk / PV"]
  VSW["vSwitch lab"]
  VPC["VPC lab hoặc VPC chia sẻ"]
  DNS -.->|"có thể tham chiếu"| LB
  SVC -->|"cần"| LB
  SVC -->|"chạy trên"| ACK
  ECS -->|"gắn"| DISK
  LB -->|"dùng"| VSW
  ECS -->|"dùng"| VSW
  RDS -->|"dùng"| VSW
  NAT -->|"dùng"| VSW
  NAT -->|"liên kết"| EIP
  VSW -->|"thuộc"| VPC
~~~

Sơ đồ minh họa **quan hệ nghiệp vụ/tài nguyên** để lập kế hoạch. Cách tạo và quản lý ALB, PV hoặc node bởi ACK thay đổi theo add-on và cấu hình; cần kiểm tra quan hệ thực trên account. Nếu DNS hoặc consumer ngoài phạm vi còn sử dụng load balancer, **không được xóa load balancer chỉ vì tag của nó khớp**.

### 4.2. Bảng kiểm phụ thuộc theo dịch vụ

| Tài nguyên định xóa | Những thứ cần kiểm tra trước | Rủi ro khi xóa vội |
| --- | --- | --- |
| ECS instance | Data/system disk, release-with-instance, ENI, EIP, snapshot, image, Auto Scaling, SSH key, dữ liệu trên local disk | Mất dữ liệu; disk/snapshot/EIP độc lập vẫn tính phí |
| ACK cluster | Workload/Service/Ingress, node pool, subscription ECS, PV/PVC, disk, ALB/CLB, NAT, vSwitch, SG, log, ROS resources | Cluster mất nhưng storage/LB/node còn; hoặc xóa node đang phục vụ workload khác |
| OSS bucket | Object hiện tại, mọi version, delete marker, multipart upload dang dở, lifecycle, replication, WORM/retention, quyền sở hữu dữ liệu | Không xóa được bucket, hoặc xóa dữ liệu không thể phục hồi |
| RDS instance | Primary/read-only replica, backup, recycle bin, endpoint được app sử dụng, backup retention sau release, dữ liệu cần khôi phục | Dữ liệu bị mất; backup còn phí; replica bị xóa theo |
| ALB/CLB | Listener, backend server, service K8s, DNS, các ứng dụng đang dùng | Gián đoạn luồng truy cập còn hoạt động |
| NAT Gateway / EIP | SNAT/DNAT, EIP association, route, shared egress | Mất đường ra Internet của tài nguyên ngoài lab |
| vSwitch / VPC | ENI, ECS, RDS, NAT, LB, route table, network ACL, CEN/peering và quan hệ chia sẻ | Xóa bị chặn hoặc làm gián đoạn môi trường khác |
| Security Group | ECS/ENI đang gắn, policy tham chiếu từ SG khác | Lỗi phụ thuộc hoặc mất cấu hình bảo vệ |
| RAM role/secret/KMS key | Workload, backup, dữ liệu đã mã hóa, pipeline khác sử dụng | Mất quyền giải mã hoặc làm hỏng hệ thống khác |
| ROS stack / Terraform state | Stack ID, template state, `DeletionPolicy`, `RetainResources`, tài nguyên được quản lý bên ngoài | Xóa lệch trạng thái IaC, giữ sót hoặc xóa tài nguyên cần giữ |

Đặc biệt với **ECS**, tài liệu Alibaba Cloud xác nhận release instance có thể xóa **local disk, system disk và data disk được cấu hình release theo instance**; nhưng **disk tách rời, EIP và snapshot còn lại** có thể tiếp tục tính phí. Với **ACK**, xóa cluster có thể tự xử lý một phần node nhưng vẫn để lại subscription nodes, storage volumes và các thành phần mạng. Với **RDS**, backup retention sau release có thể tiếp tục tạo phí. Những hành vi này phải kiểm tra theo sản phẩm/billing model trước khi xác nhận kế hoạch.

### 4.3. Quy tắc ưu tiên và thành phần dùng chung

Có thể xem quan hệ **dependent → dependency** là một cạnh của đồ thị. Khi xóa cả hai, hãy xử lý **dependent trước dependency**. Nhưng việc có thứ tự topo hợp lệ **chưa đủ**: cần đảm bảo dependency không có consumer **ngoài tập ứng viên**.

Ví dụ:

~~~text
Tập ứng viên đã xác minh: {ECS-test, ENI-test, vSwitch-test}
Quan hệ: ECS-test -> ENI-test -> vSwitch-test
Tham chiếu bên ngoài: RDS-shared -> vSwitch-test

Kết luận:
  ECS-test có thể được lên kế hoạch xóa sau khi backup/check riêng.
  ENI-test có thể được kiểm tra gỡ sau ECS-test.
  vSwitch-test phải BLOCKED: RDS-shared còn dùng.
~~~

Nếu không thể xác định quan hệ hoặc kết quả scan không đầy đủ, ghi **UNKNOWN/BLOCKED** và chuyển tới owner. Không dùng `force` để vượt kiểm tra phụ thuộc khi chưa hiểu tác động.

## 5. Dry-run và phê duyệt trước khi xóa

### 5.1. Quy trình hai pha

**Pha 1 — Plan (chỉ đọc):**

1. Xác minh STS identity, account allowlist và region allowlist.
2. Lấy inventory theo tag; kết hợp API từng dịch vụ để tìm tài nguyên con và tài nguyên không gắn tag.
3. Kiểm tra expiry, ownership, dữ liệu/backup, cờ protect và trạng thái billing.
4. Phân tích dependency graph, tìm consumer ngoài scope, xử lý vòng phụ thuộc hoặc dữ liệu thiếu.
5. Tạo **bản kê plan bất biến**: resource ID, region, loại, thao tác dự kiến, rủi ro, prerequisite, owner, trạng thái và checksum/hash.
6. Đưa plan cho owner và người có thẩm quyền xét duyệt; rủi ro cao cần phê duyệt độc lập.

**Pha 2 — Apply (chỉ khi được cho phép):**

1. Nạp đúng **plan đã duyệt**, kiểm tra hash/số lượng/expiry thời gian cho phép.
2. Revalidate từng resource ID, AccountId, ARN/role, tag, bảo vệ, backup và dependency **ngay trước thao tác** để chống drift/race.
3. Chỉ gọi thao tác có trong allowlist; dừng nếu phát hiện resource mới, tag thay đổi, phát sinh consumer ngoài scope hoặc trạng thái không khớp.
4. Chờ API/console trả trạng thái hoàn tất, truy vấn lại và ghi kết quả; thực thi bước tiếp theo khi dependency thật đã được giải phóng.
5. Đối chiếu inventory và chi phí sau cleanup, ghi các tài nguyên **retained/pending/manual**.

**Dry-run của bài học** có nghĩa script **không gọi API xóa**. Nó chỉ lập plan; một `--dry-run` tự định nghĩa của script không chứng minh rằng API dịch vụ hỗ trợ dry-run native. Không nhầm với tham số `DryRun` của từng API nếu có.

### 5.2. Trạng thái của từng tài nguyên trong plan

| Trạng thái | Ý nghĩa | Quyết định |
| --- | --- | --- |
| `DISCOVERED` | Tìm thấy, chưa phân tích | Không xóa |
| `REVIEW` | Chờ xác nhận owner, dữ liệu hoặc quota | Không xóa |
| `BLOCKED` | Có consumer ngoài scope, retention/protect hoặc dependency không rõ | Không xóa |
| `READY` | Đủ điều kiện kỹ thuật và policy để đưa vào plan | Chờ phê duyệt |
| `APPROVED` | Resource ID và hành động được phê duyệt trong plan cố định | Revalidate trước xóa |
| `DELETING` | Đã gọi API và đang chờ trạng thái cuối | Không gửi lệnh trùng bừa bãi |
| `DELETED` | API/console xác nhận không còn resource trong phạm vi kiểm tra | Tiếp tục kiểm tra billing/lệ thuộc |
| `RETAINED` | Cố ý giữ lại, có owner và thời hạn xét lại | Theo dõi chi phí và trách nhiệm |
| `FAILED` | Xóa lỗi hoặc trạng thái không chắc chắn | Dừng nhánh phụ thuộc và điều tra |

Một resource `READY` hoặc có tag hết hạn **không tự động là `APPROVED`**. Điều này giúp tránh automation xóa ngoài ý muốn khi một tag được gắn nhầm.

### 5.3. Mẫu manifest kế hoạch

~~~json
{
  "planId": "cleanup-pr-248-v1",
  "accountId": "1111222233334444",
  "regionAllowlist": ["cn-hangzhou"],
  "batchId": "pr-248-20261129",
  "generatedAt": "2026-12-02T09:05:00Z",
  "approval": {
    "status": "PENDING",
    "owner": "team-platform",
    "approvedBy": null,
    "planSha256": null
  },
  "actions": [
    {
      "resourceId": "i-example-a",
      "type": "ECS::Instance",
      "action": "RELEASE",
      "state": "REVIEW",
      "reason": "Cần xác minh disk và snapshot"
    },
    {
      "resourceId": "vpc-shared-example",
      "type": "VPC::VPC",
      "action": "RETAIN",
      "state": "BLOCKED",
      "reason": "VPC dùng chung với môi trường khác"
    }
  ]
}
~~~

Hash phải tính trên một biểu diễn ổn định của plan đã được đóng băng; không ghi `approvedBy` giả để “hợp thức hóa” kế hoạch. Mọi thay đổi resource list, order hoặc tham số xóa phải tạo **bản plan mới** và phê duyệt lại.

## 6. Ví dụ lập kế hoạch có kiểm tra phụ thuộc bằng Python

Đây là **mã thực hành chỉ xử lý manifest cục bộ**, không kết nối Alibaba Cloud và **không xóa tài nguyên**. Mục tiêu là học cách chọn đúng ứng viên, chặn dependency ngoài phạm vi, rồi sắp xếp thứ tự đề xuất.

Giả sử tệp inventory đã được tổng hợp bằng công cụ đọc API và được reviewer xác nhận có đủ quan hệ:

~~~json
{
  "scope": {
    "accountId": "1111222233334444",
    "regionId": "cn-hangzhou",
    "batchId": "pr-248-20261129",
    "nowUtc": "2026-12-02T09:00:00+00:00"
  },
  "resources": [
    {
      "id": "i-test-a",
      "accountId": "1111222233334444",
      "regionId": "cn-hangzhou",
      "tags": {
        "environment": "sandbox",
        "cleanup-batch": "pr-248-20261129",
        "owner": "team-platform",
        "expires-at": "2026-12-01T12:00:00+00:00"
      },
      "dependencies": ["vsw-test-a"],
      "reviewed": true
    },
    {
      "id": "vsw-test-a",
      "accountId": "1111222233334444",
      "regionId": "cn-hangzhou",
      "tags": {
        "environment": "sandbox",
        "cleanup-batch": "pr-248-20261129",
        "owner": "team-platform",
        "expires-at": "2026-12-01T12:00:00+00:00"
      },
      "dependencies": ["vpc-shared-a"],
      "reviewed": true
    },
    {
      "id": "vpc-shared-a",
      "accountId": "1111222233334444",
      "regionId": "cn-hangzhou",
      "tags": {"environment": "shared", "protect": "true"},
      "dependencies": [],
      "reviewed": true
    }
  ]
}
~~~

Lưu ý: `dependencies` mô tả resource này **dùng** những resource nào; thông tin đó cần lấy từ API/console dịch vụ và xác minh đầy đủ, không chỉ suy từ tên resource hay tag. Với `i-test-a` và `vsw-test-a`, VPC dùng chung không thuộc tập ứng viên nên sẽ được giữ lại.

Mã dưới đây nhận JSON qua standard input, chỉ in kế hoạch hoặc từ chối:

~~~python
import json
import sys
from datetime import datetime, timezone
from collections import defaultdict, deque


def parse_time(value):
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        raise ValueError("Thời điểm phải có timezone")
    return dt.astimezone(timezone.utc)


def candidate(resource, scope):
    tags = resource.get("tags", {})
    required = (
        resource.get("accountId") == scope["accountId"]
        and resource.get("regionId") == scope["regionId"]
        and tags.get("environment") == "sandbox"
        and tags.get("cleanup-batch") == scope["batchId"]
        and bool(tags.get("owner"))
        and tags.get("protect") != "true"
        and resource.get("reviewed") is True
    )
    if not required or not tags.get("expires-at"):
        return False
    return parse_time(tags["expires-at"]) <= parse_time(scope["nowUtc"])


def plan(document):
    scope = document["scope"]
    rows = document["resources"]
    ids = [r["id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("Trùng resource ID")

    by_id = {r["id"]: r for r in rows}
    selected = {r["id"] for r in rows if candidate(r, scope)}

    # Không đủ bằng chứng nếu có tham chiếu tới ID ngoài bản kê.
    for r in rows:
        for dependency_id in r.get("dependencies", []):
            if dependency_id not in by_id:
                raise ValueError(
                    "Thiếu dependency trong inventory: " + dependency_id
                )

    # Một tài nguyên không được chọn mà phụ thuộc vào ứng viên
    # có nghĩa ứng viên đó có external dependent và phải chặn.
    blocked = []
    for r in rows:
        if r["id"] not in selected:
            for dependency_id in r.get("dependencies", []):
                if dependency_id in selected:
                    blocked.append((dependency_id, r["id"]))
    if blocked:
        raise ValueError("Ứng viên đang được dùng ngoài scope: " + str(blocked))

    # Cạnh A -> B: A phụ thuộc B, phải xử lý A trước B.
    next_ids = defaultdict(list)
    indegree = {rid: 0 for rid in selected}
    for rid in selected:
        for dependency_id in by_id[rid].get("dependencies", []):
            if dependency_id in selected:
                next_ids[rid].append(dependency_id)
                indegree[dependency_id] += 1

    queue = deque(sorted(rid for rid, deg in indegree.items() if deg == 0))
    order = []
    while queue:
        rid = queue.popleft()
        order.append(rid)
        for dependency_id in sorted(next_ids[rid]):
            indegree[dependency_id] -= 1
            if indegree[dependency_id] == 0:
                queue.append(dependency_id)

    if len(order) != len(selected):
        raise ValueError("Đồ thị phụ thuộc có vòng, cần review thủ công")

    return {
        "mode": "PLAN_ONLY",
        "candidateIds": sorted(selected),
        "proposedOrder": order,
        "excludedIds": sorted(set(ids) - selected),
        "requiresManualApproval": True
    }


if __name__ == "__main__":
    inventory = json.load(sys.stdin)
    print(json.dumps(plan(inventory), ensure_ascii=False, indent=2))
~~~

Đầu ra ví dụ:

~~~json
{
  "mode": "PLAN_ONLY",
  "candidateIds": ["i-test-a", "vsw-test-a"],
  "proposedOrder": ["i-test-a", "vsw-test-a"],
  "excludedIds": ["vpc-shared-a"],
  "requiresManualApproval": true
}
~~~

**Giới hạn của ví dụ:** mã giả định rằng nguồn `inventory` đã có **đầy đủ mọi consumer và dependency liên quan**. Chương trình không tự phát hiện tài nguyên ngoài danh sách, không kiểm tra trạng thái cloud theo thời gian thực, không xử lý toàn bộ trạng thái dịch vụ và không thực hiện xóa. Trong sản phẩm thực tế, hệ thống phải xác nhận độ phủ API, owner, lock/retention, trạng thái và dependency trước khi chuyển `PLAN_ONLY` sang một quy trình apply độc lập có phê duyệt.

## 7. Quy trình teardown theo từng nhóm dịch vụ

Không tồn tại một thứ tự duy nhất đúng cho mọi kiến trúc. Lựa chọn bước xóa theo **đồ thị phụ thuộc thật** và công cụ đang sở hữu vòng đời tài nguyên. Thứ tự tham khảo:

1. **Đóng nguồn tạo mới:** tắt hoặc khóa các pipeline/Auto Scaling/Job có khả năng tự tạo lại tài nguyên; đóng DNS/traffic test sau khi xác minh consumer.
2. **Xử lý workload và dữ liệu:** dừng workload thử nghiệm, kiểm tra dữ liệu cần lưu, snapshot/backup và các endpoint đang phục vụ.
3. **Xóa hoặc teardown tầng ứng dụng/cluster:** Ingress/Service/ACK/Function Compute/triggers theo owner và công cụ quản lý; xem danh sách thành phần mà cloud sẽ xóa và giữ.
4. **Xóa compute và dịch vụ độc lập:** ECS/ECI, ALB/CLB, RDS, bucket OSS nếu đã đủ điều kiện; chờ trạng thái kết thúc.
5. **Gỡ tài nguyên mạng:** EIP association, NAT, ENI, Security Group, vSwitch và cuối cùng VPC nếu **toàn bộ VPC** thật sự thuộc phiên thử.
6. **Hậu kiểm:** disk, snapshot, log, backup, DNS, role, subscription, phí còn phát sinh và dữ liệu được giữ.

### 7.1. ECS: release có tác động dây chuyền

Trước release, xem cụ thể **disk nào sẽ bị xóa cùng instance** và disk/snapshot/EIP nào sẽ giữ lại. Với ECS theo giờ, chức năng **release protection** có thể chặn thao tác release thủ công; không tự động tắt bảo vệ để ép xóa. Cần điều phối qua owner và người duyệt nếu định thay đổi trạng thái bảo vệ.

- **System disk và local disk:** có thể mất khi instance được release; sao lưu hoặc image nếu cần giữ.
- **Data disk:** kiểm tra `DeleteWithInstance`/cấu hình release-with-instance; data disk tạo độc lập có thể còn tồn tại và tiếp tục tính phí.
- **EIP:** tùy cách gắn mà có thể vẫn tồn tại, cần giải phóng riêng sau khi xác minh không còn sử dụng.
- **Snapshot:** có thể độc lập với instance và còn tính phí.
- **Auto Scaling:** nếu không đóng nguồn sinh instance, tài nguyên có thể được tái tạo sau khi xóa.

Đừng chỉ đếm số ECS còn lại để kết luận môi trường đã hết chi phí.

### 7.2. ACK và thành phần do Kubernetes sinh ra

ACK có thể liên kết với ECS nodes, ECI/ACS, NAT, VPC/vSwitch, Security Group, ALB/CLB và persistent volumes. Khi xóa cluster, giao diện ACK cho phép xem những tài nguyên sẽ bị xóa hoặc giữ lại. Hành vi release node phụ thuộc loại node pool và billing model. **Subscription node và storage volume** là nhóm thường cần xử lý thủ công sau xóa.

Nên kiểm tra:

- Deployment, StatefulSet, Job/CronJob, Ingress/Service và những workload còn chạy.
- PV/PVC, disk, snapshot, storage class reclaim policy; `Delete` và `Retain` cho PV có ý nghĩa khác nhau.
- Load balancer sinh từ Kubernetes Service; khi xóa Service, xác minh LB thực sự đã được dọn.
- Node pool, subscription ECS, EIP, NAT và mạng đang được cluster chia sẻ.
- Các resource còn lại trong **ROS stack do ACK quản lý** nếu có.

**Không giả định xóa cluster sẽ tự xóa tất cả tài nguyên liên quan.** Đối chiếu danh sách còn lại bằng console/API dịch vụ và dữ liệu billing.

### 7.3. RDS: bảo vệ dữ liệu trước khi release

Trước khi xóa RDS, xác minh đây là dữ liệu giả lập hoặc đã được owner phê duyệt mất dữ liệu. Kiểm tra replica, kết nối còn hoạt động và chính sách backup trước khi release. Với **RDS for MySQL**, một số loại instance được đưa vào **Recycle Bin** sau release; khả năng khôi phục phụ thuộc loại instance và điều kiện sản phẩm, không thể coi recycle bin là backup đảm bảo.

Với RDS for MySQL cloud disk được mua từ **01/02/2024**, tài liệu hiện hành nêu chính sách giữ backup sau release có thể mặc định giữ **bản backup mới nhất**. Backup còn lại có thể bắt đầu tính phí sau thời gian miễn phí tương ứng. Không xóa backup chỉ để giảm chi phí nếu còn yêu cầu khôi phục; nếu không cần giữ, đưa việc xử lý backup vào plan riêng đã duyệt.

### 7.4. OSS: bucket không trống và dữ liệu có retention

Một bucket có thể chứa object hiện tại, **version cũ**, **delete marker**, multipart upload chưa hoàn thành và object bị khóa bởi **WORM/retention**. Với bucket bật versioning, gọi xóa object không kèm version ID thường chỉ tạo delete marker; **dữ liệu version cũ vẫn tồn tại**.

Trước khi xóa bucket:

1. Xác nhận bucket không chứa dữ liệu của tenant hoặc job khác; object key/prefix không phải ranh giới sở hữu đủ tin cậy.
2. Kiểm tra versioning, lifecycle, multipart upload, replication, logging, retention và pháp lý.
3. Nếu dữ liệu thực sự được phép xóa, xử lý **từng lớp version/marker/part** theo hướng dẫn OSS; không giả định thao tác xóa một lần làm bucket rỗng.
4. Với WORM đang trong thời hạn bảo vệ, **không cố vượt chính sách**; giữ bucket và lên lịch xét lại khi hết hạn.
5. Kiểm tra bucket đã xóa thật và chi phí lưu trữ còn lại.

### 7.5. NAT, EIP, vSwitch và VPC

Alibaba Cloud kiểm tra phụ thuộc khi xóa **vSwitch/VPC**. Trước khi xóa vSwitch cần bảo đảm không dùng chung, không còn resource bên trong và đã gỡ các liên kết route table/network ACL liên quan. Trước khi xóa VPC cần giải phóng tài nguyên bên trong và gỡ kết nối mạng khác như **CEN**.

Ví dụ thứ tự khi toàn bộ cụm mạng thuộc lab: **xóa workload/ENI → gỡ SNAT/DNAT và liên kết dịch vụ → xử lý NAT Gateway/EIP → xóa vSwitch → xóa VPC**. Thực tế phải điều chỉnh theo từng liên kết. Nếu VPC được chia sẻ, chỉ xóa phần vSwitch hoặc tài nguyên riêng đã xác minh và **giữ nguyên VPC**.

## 8. Khi tài nguyên thuộc ROS hoặc Terraform

Nếu môi trường được tạo bởi **Resource Orchestration Service (ROS)** hoặc **Terraform**, nên dọn qua **công cụ đã tạo hạ tầng** để tránh tình trạng state/template nghĩ tài nguyên vẫn tồn tại trong khi cloud đã bị xóa bằng CLI.

### 8.1. Với ROS stack

ROS hỗ trợ xóa stack và chọn **Retain Resources** hoặc **Release Resources**. Thuộc tính `DeletionPolicy` của từng resource cũng có thể quyết định giữ hay xóa khi resource bị loại khỏi stack. Cần xem stack có đang xử lý create/update hay không, kiểm tra danh sách resource thực tế, quyết định rõ những thành phần nào được giữ rồi mới gọi thao tác xóa.

| Tình huống | Cách xử lý |
| --- | --- |
| Stack chỉ chứa tài nguyên tạm, không có consumer ngoài scope | Review `DeleteStack` và danh sách sẽ release |
| Stack có DB cần giữ | Đặt/chọn cơ chế retain cho DB, xác minh kết quả và ownership tiếp theo |
| Stack có VPC/role dùng chung | Không cho stack tự xóa dependency dùng chung; kiểm tra policy và quan hệ trước |
| Stack xóa dở | Xem lỗi/stack event, chờ trạng thái cuối, lập kế hoạch cho orphan còn lại |

### 8.2. Với Terraform

Xác định **workspace, state backend, provider/account/region, module và resource address** trước khi chạy plan/destroy. Không chạy một lệnh destroy từ thư mục lạ chỉ vì một tài nguyên có tag cần dọn.

Quy trình gợi ý:

1. Chọn đúng state/workspace cho `cleanup-batch`; đảm bảo state lock và account/region chính xác.
2. Lấy kế hoạch destroy và đối chiếu resource ID trong plan với inventory/tag/dependency.
3. Xác định resource chia sẻ cần giữ; điều chỉnh module/state theo quy trình được duyệt trước khi apply.
4. Chỉ phê duyệt plan khi không có resource ngoài scope và rollback/backup đã được xem xét.
5. Sau apply, kiểm tra cả state và tài nguyên thực tế; điều tra orphan do tạo thủ công hoặc provider chưa quản lý.

Chỉ đặt tag đúng không đủ để Terraform biết resource nào được phép destroy; quyền sở hữu nằm ở **state/resource address** và chính sách tổ chức.

## 9. Hậu kiểm: xóa xong có thật sự hết tài nguyên và chi phí?

Xác nhận cleanup thành công phải dựa trên **bằng chứng**, không chỉ phản hồi thành công của một API xóa. Một tài nguyên có thể ở trạng thái `Deleting`, một phiên bản OSS vẫn còn hoặc một backup RDS được giữ có chủ đích.

| Lớp hậu kiểm | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| Danh tính | Xóa bằng đúng account/role/region? | STS AccountId/Arn, yêu cầu được audit |
| Resource chính | ECS/ACK/RDS/OSS theo plan đã vào trạng thái cuối? | API/console của dịch vụ, ID và timestamp |
| Dependency | ENI, NAT/EIP, vSwitch, ALB/CLB, PV, disk còn không? | Inventory lần 2, dependency graph cập nhật |
| Resource được giữ | Backup/snapshot/log có owner và thời hạn review chưa? | `RETAINED` kèm lý do, chi phí dự kiến |
| IaC | ROS stack/Terraform state phản ánh đúng? | Stack event/state plan, không drift vô chủ |
| Audit | Có truy vết người tạo plan, người phê duyệt, lệnh và kết quả không? | ActionTrail/event, log pipeline đã loại secret |
| Billing | Sau thời gian dữ liệu phí cập nhật, còn khoản phát sinh nào? | Báo cáo billing/cost theo account, tag, dịch vụ |

**Chi phí không nhất thiết giảm ngay lập tức trên dashboard.** Một số sản phẩm thanh toán theo chu kỳ, báo cáo có độ trễ, hoặc các khoản phí gắn với backup/snapshot/đăng ký vẫn còn. Nếu đến kỳ kiểm tra vẫn có phí không giải thích được, đối chiếu invoice theo loại dịch vụ và resource ID; không tự động xóa những resource chưa được duyệt.

### 9.1. Quy trình xử lý cleanup dở dang

Giả sử ECS đã xóa nhưng NAT/VPC không thể xóa:

1. Dừng nhánh teardown mạng, ghi mã lỗi, resource ID và thời điểm.
2. Truy vấn lại NAT/SNAT/DNAT, EIP, ENI, route, vSwitch và consumer ngoài scope.
3. Nếu phát hiện consumer không thuộc lab, **giữ lại** và báo owner; không “force” VPC chỉ để đạt trạng thái rỗng.
4. Nếu có orphan đúng scope, tạo plan bổ sung, kiểm tra backup/phụ thuộc và xin phê duyệt phần thay đổi.
5. Chạy lại kiểm kê và cập nhật báo cáo: `DELETED` / `RETAINED` / `FAILED` cùng owner và ngày xử lý tiếp.

Thiết kế cleanup **idempotent**: chạy lại pha inventory/plan không sinh thêm xóa, còn pha apply phải kiểm tra trạng thái resource trước mỗi thao tác. Lỗi `NotFound` chỉ được xem là “đã xong” khi xác minh đúng account/region/resource ID và không còn đối tượng liên quan; tránh coi mọi lỗi `NotFound` là thành công.

## 10. Vận hành tự động có kiểm soát

### 10.1. Kiến trúc pipeline đề xuất

~~~mermaid
flowchart TB
  S["Scheduler / pipeline định kỳ"]
  I["Inventory theo account/region/tag"]
  V["Revalidate ownership, TTL,<br/>backup, dependency và billing"]
  P["Sinh dry-run plan + hash"]
  A{"Owner / approver xác nhận?"}
  C["Apply từng thao tác trong allowlist<br/>với role riêng"]
  R["Kiểm kê lại + audit + billing"]
  B["BLOCKED / REVIEW<br/>đưa vào danh sách xử lý"]
  S --> I --> V --> P --> A
  V -->|"không đủ điều kiện"| B
  A -->|"Không"| B
  A -->|"Có"| C --> R
  R -->|"còn orphan/phí"| B
~~~

Tách **read-only inventory role** khỏi **cleanup role** được cấp quyền xóa hữu hạn. Pipeline nên giới hạn account/region/tag ở cả tham số và chính sách RAM khi API hỗ trợ điều kiện resource/tag. Với operation không hỗ trợ resource-level permission, cần giảm bề mặt quyền bằng account riêng cho lab, approval chặt và kiểm tra resource ID tại runtime.

Một số biện pháp bổ sung:

- **Giới hạn tốc độ và batch size:** không xóa hàng trăm resource một lúc; xử lý retry theo trạng thái API và rate limit.
- **Đóng băng kế hoạch:** ký/hash danh sách trước approval; việc bổ sung resource mới đòi hỏi plan mới.
- **Revalidate khi apply:** inventory ở thời điểm plan có thể đã cũ; quyền sử dụng/backup/protect có thể thay đổi.
- **Báo cáo theo owner:** thông báo các tài nguyên sắp hết hạn, yêu cầu gia hạn khi còn dùng.
- **Bảo vệ dữ liệu:** không lưu AccessKey, secret, dữ liệu RDS/OSS vào log; giữ metadata, request ID và quyết định.
- **Kết quả kiểm toán:** lưu cả thao tác bị từ chối, nguyên nhân và người giải quyết; ActionTrail ghi cloud API được hỗ trợ, log quyết định nghiệp vụ do pipeline tự tạo.
- **Ưu tiên kiến trúc account riêng:** dọn môi trường tạm trong account tách biệt đơn giản và an toàn hơn chia sẻ hoàn toàn account production.

### 10.2. Mô hình trạng thái kế hoạch

~~~text
DISCOVERED
   |
   v
REVIEW ----- thiếu owner/dependency/retention ----> BLOCKED
   |
   v
READY ---> APPROVAL PENDING ---> APPROVED
                                      |
                                      v
                                REVALIDATION
                                 /          \
                              FAILED       PASS
                                |            |
                              BLOCKED      DELETING
                                           /     \
                                        FAILED  DELETED
                                                  |
                                             POST-CHECK
                                            /         \
                                         FOLLOW-UP   VERIFIED
~~~

Tách trạng thái giúp vận hành không phải đoán xem tài nguyên đã được xóa, mới xếp hàng xóa hay đang bị lỗi phụ thuộc.

## 11. Bài thực hành: dọn sandbox Spring Boot theo tag

**Tình huống giả định:** một pipeline tạo môi trường `pr-248-20261129` trong account lab vùng `cn-hangzhou`. Môi trường có 2 ECS, 1 RDS MySQL dùng dữ liệu giả, 1 OSS bucket, 1 EIP, 1 NAT Gateway, 1 vSwitch và 1 Security Group. **VPC là tài nguyên dùng chung** với một đội khác. Tag `expires-at` đã qua. Học viên chỉ được phép **lập kế hoạch và trình duyệt**, không trực tiếp xóa resource thật trong bài này.

### Nhiệm vụ 1 — Lập inventory

1. Xác minh `aliyun sts get-caller-identity --profile lab-readonly` và AccountId/Arn dự kiến.
2. Tại Resource Center, lọc theo `cleanup-batch=pr-248-20261129`, `environment=sandbox` và region. Xuất inventory hoặc dùng API với phân trang đầy đủ.
3. Bổ sung tài nguyên không có tag qua ECS/ACK/OSS/RDS/VPC API và sơ đồ mạng. Đặc biệt kiểm tra disk, snapshot, ENI, load balancer, EIP và backup.
4. Ghi owner, tag, expiration, loại billing, data class, phụ thuộc và dấu protect/retention.

### Nhiệm vụ 2 — Lập dependency graph

Vẽ các cạnh theo `dependent → dependency`. Với mỗi tài nguyên, kiểm tra có consumer bên ngoài batch hay không; ví dụ:

~~~text
ECS-test-1 -> vSwitch-test -> VPC-shared
ECS-test-2 -> vSwitch-test
RDS-test   -> vSwitch-test
NAT-test   -> vSwitch-test
NAT-test   -> EIP-test
~~~

Thêm các cạnh có thực từ disk/ENI/Security Group; **không xóa VPC-shared**. Nếu vSwitch còn liên kết từ workload của đội khác, đánh dấu `BLOCKED`.

### Nhiệm vụ 3 — Đánh giá dữ liệu, backup và tài nguyên bị giữ

- RDS: owner xác nhận dữ liệu giả, chính sách giữ backup sau release và yêu cầu khôi phục.
- OSS: xác minh bucket, object versions, multipart parts, WORM và dữ liệu không thuộc batch.
- ECS: rà soát disk, snapshot, EIP association, release protection và Auto Scaling.
- NAT/EIP: rà soát SNAT/DNAT/route và network consumer khác.
- VPC chung: ghi `RETAINED`, chủ sở hữu và lý do.

### Nhiệm vụ 4 — Sinh dry-run plan

Dùng mẫu `plan.json` ở phần 5 hoặc code `PLAN_ONLY` ở phần 6 để tạo thứ tự đề xuất. Plan phải ghi **đúng resource ID** và hành động, từ chối ứng viên chưa kiểm tra phụ thuộc hoặc vi phạm `protect`. Gắn người duyệt và hash của plan.

### Nhiệm vụ 5 — Trình bày phương án hậu kiểm

Mô tả cách xác minh ECS/RDS/OSS đã không còn, kiểm tra disk, backup, EIP, NAT và log, so sánh chi phí sau khi bảng giá/cước được cập nhật. Xác định người sẽ chịu trách nhiệm cho `RETAINED` và `FAILED`.

**Sản phẩm cần nộp:** bảng inventory có account/region/ID/tag, sơ đồ dependency, bản plan `PLAN_ONLY` với trạng thái, danh sách blocker, ma trận backup/retention, và checklist hậu kiểm kèm owner.

### 11.1. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Chọn đúng phạm vi | Không có tài nguyên ngoài account/region/cleanup-batch; VPC chung được giữ |
| Phân biệt tag và quyền | Có kiểm tra owner, TTL, protect, consumer và RAM thực tế |
| Đồ thị phụ thuộc | Tất cả resource có dependency quan trọng; thứ tự xóa hợp lý; external refs được chặn |
| Bảo vệ dữ liệu | RDS/OSS/backup/retention được quyết định rõ, có owner xác nhận |
| Dry-run | Không gọi API delete; có plan ID/hash và bằng chứng review |
| Hậu kiểm | Có checklist resource, orphan, billing, audit và xử lý thất bại |

## 12. Câu hỏi tự kiểm tra

1. Vì sao tài nguyên có đủ tag `environment=sandbox` và `expires-at` đã qua vẫn chưa đủ điều kiện để xóa?
2. Resource Center lọc ra 30 tài nguyên nhưng API SearchResources trả về 20 tài nguyên. Những điều kiện phân trang và quyền nào cần kiểm tra?
3. ECS có data disk độc lập và một EIP. Xóa ECS có chắc kết thúc phí của cả ba tài nguyên không?
4. Một RDS thuộc batch được gắn vào vSwitch mà dự định xóa. Vì sao phải xác nhận RDS đã release hoàn toàn trước khi gọi xóa vSwitch?
5. OSS bucket có versioning, bạn xóa tất cả current object bằng `DeleteObject`. Vì sao bucket vẫn có thể chưa rỗng?
6. Nếu một workload ngoài batch sử dụng NAT Gateway được gắn tag của batch, hệ thống plan nên làm gì?
7. Khi ROS stack có `DeletionPolicy: Retain` cho RDS, xóa stack sẽ ảnh hưởng thế nào tới trách nhiệm kiểm kê và billing của DB?
8. Sau cleanup, dashboard vẫn có phí backup RDS. Có thể kết luận cleanup thất bại hay phải điều tra chính sách retention và kỳ tính phí?
9. Vì sao việc revalidate resource ID, tag và dependency sau approval cần thiết, dù bản kê chỉ được tạo vài phút trước đó?

## 13. Sai lầm thường gặp

- **Xóa theo một tag duy nhất:** dễ quét cả tài nguyên dùng chung hoặc resource bị gắn tag nhầm.
- **Không phân trang kết quả kiểm kê:** bỏ sót ứng viên và sai báo cáo “đã dọn sạch”.
- **Không kiểm tra account/region:** tưởng truy vấn trống có nghĩa không còn resource.
- **Cho rằng xóa ECS/ACK là đã hết phí:** disk, EIP, snapshot, PV, load balancer và backup có thể còn.
- **Xóa VPC trước tài nguyên con:** bị chặn bởi dependency hoặc gây gián đoạn hệ thống dùng chung.
- **Không xét RDS backup và OSS versioning:** tưởng dữ liệu đã xóa, trong khi version hoặc backup còn tồn tại; cũng có thể vô tình hủy dữ liệu cần lưu.
- **Xóa trực tiếp tài nguyên do Terraform/ROS quản lý:** dẫn đến state drift và quy trình rollback khó kiểm soát.
- **Bỏ qua approval hoặc revalidation:** plan cũ có thể trở thành nguy hiểm khi tài nguyên đổi owner/consumer.
- **Coi mọi lỗi `NotFound` là thành công:** che khuất sai account/region hoặc yêu cầu API chưa hoàn tất.
- **Chỉ xét resource mà không xét hóa đơn:** cước có độ trễ, các khoản subscription hoặc storage còn lại cần điều tra.

## 14. Tài liệu tham khảo chính thức

Các tài liệu sau của Alibaba Cloud hỗ trợ tra cứu hành vi theo dịch vụ/phiên bản; trước khi thao tác thật phải kiểm tra thêm quyền, loại tài nguyên và region đang sử dụng:

1. [Resource Center overview — tìm kiếm tài nguyên đa sản phẩm và region](https://www.alibabacloud.com/help/en/resource-management/resource-center/product-overview/resource-center-overview).
2. [Search for resources — lọc và xuất inventory ở Resource Center](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/search-for-resources-3).
3. [SearchResources API — Filter, Tag, MaxResults, NextToken](https://www.alibabacloud.com/help/en/resource-management/resource-center/developer-reference/api-resourcecenter-2022-12-01-searchresources).
4. [Use tags to query cloud resources](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/use-tags-to-query-cloud-resources).
5. [Tag API ListTagResources](https://www.alibabacloud.com/help/en/resource-management/tag/developer-reference/api-tag-2018-08-28-listtagresources).
6. [ECS — Release an instance; disk, EIP, snapshot và release protection](https://www.alibabacloud.com/help/en/ecs/user-guide/release-an-instance).
7. [ACK — Delete a cluster và xử lý tài nguyên còn lại](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/user-guide/delete-a-cluster-1).
8. [RDS MySQL — Release or unsubscribe from an instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/release-or-unsubscribe-from-an-instance).
9. [RDS MySQL — Backup retention after instance release](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances).
10. [OSS — Delete a bucket](https://www.alibabacloud.com/help/en/oss/user-guide/delete-buckets).
11. [OSS — Versioning và xóa từng object version](https://www.alibabacloud.com/help/en/oss/user-guide/manage-objects-in-a-versioning-enabled-bucket).
12. [OSS — WORM retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/oss-retention-policies).
13. [VPC và vSwitch — điều kiện xóa](https://www.alibabacloud.com/help/en/vpc/vpc-and-vswitch).
14. [ROS — Delete a stack và giữ tài nguyên](https://www.alibabacloud.com/help/en/ros/user-guide/delete-a-stack).
15. [ROS — DeletionPolicy Retain/Delete](https://www.alibabacloud.com/help/en/ros/user-guide/remove-a-resource-from-a-stack).

**Kết quả cần ghi nhớ:** quy trình cleanup đáng tin cậy đi theo chuỗi **định danh batch → inventory đầy đủ → xác minh sở hữu/dữ liệu → phân tích phụ thuộc → dry-run plan → approval → revalidation → teardown → hậu kiểm resource và chi phí**. Tag là tín hiệu để tìm tài nguyên; quyết định xóa cần dựa trên bằng chứng về quyền sở hữu, quan hệ phụ thuộc và rủi ro mất dữ liệu.
