# Xây dựng inventory tài nguyên và bản đồ phụ thuộc

> **Chương:** Vận hành và quản lý thay đổi  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, phân quyền RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, tích hợp sự kiện; thiết kế hạ tầng an toàn, mở rộng được, có giám sát và kiểm soát chi phí.  
> **Phạm vi bài:** Xây dựng danh mục tài nguyên (resource inventory/CMDB) và đồ thị quan hệ giữa tài nguyên, ứng dụng, dữ liệu, đội chịu trách nhiệm. Sử dụng Resource Directory, Resource Center, Resource Group, Tag, Cloud Config, ActionTrail, ARMS và các nguồn chuyên biệt; minh họa với một hệ thống bán hàng. Các định danh và cấu hình bên dưới đều là ví dụ.

Khi có yêu cầu "Đổi Security Group này có ảnh hưởng hệ thống đặt hàng không?", việc chỉ biết tên và IP của Security Group chưa đủ. Phải biết instance/Pod/ALB nào đang dùng nó, các dịch vụ nào phụ thuộc những thành phần đó, người nào sở hữu và những giao dịch quan trọng nào sẽ bị tác động. Ngược lại, khi chi phí tăng, chỉ một danh sách tài nguyên chưa được gắn chủ sở hữu sẽ khó cho biết tài nguyên nào đang phục vụ nghiệp vụ và tài nguyên nào đã bỏ không.

**Resource inventory** trả lời "Tài nguyên nào đang tồn tại, ở đâu, do ai sở hữu, trạng thái và chi phí thế nào?". **Dependency map** trả lời "Tài nguyên hoặc dịch vụ này kết nối với ai, phụ thuộc vào điều gì và ảnh hưởng lan tới đâu?". Ghép hai góc nhìn với bằng chứng thay đổi sẽ tạo cơ sở cho quản lý cấu hình (CMDB), phân tích rủi ro, xử lý sự cố và kế hoạch thay thế/ngừng sử dụng tài nguyên.

## 1. Mục tiêu học tập và tình huống thực tế

Sau bài học, người học có thể:

1. Phân biệt **cloud resource**, **configuration item (CI)**, **business service**, **application component**, **logical resource**, **physical resource** và **dependency edge**.
2. Thiết kế schema inventory có định danh duy nhất theo account/region/type/resource ID, metadata tối thiểu, owner, environment, tag, source, thời điểm quan sát và trạng thái vòng đời.
3. Thu thập tài nguyên bằng **Resource Center**, phân nhóm bằng **Resource Directory/Resource Group/Tag**, bổ sung lịch sử/quan hệ bằng **Cloud Config** và **ActionTrail**.
4. Kết hợp quan hệ hạ tầng với topology ứng dụng từ **ARMS/tracing**, manifest ACK, cấu hình ALB, RDS, OSS và mô tả logic kinh doanh.
5. Xây đồ thị có hướng với loại quan hệ, độ tin cậy, bằng chứng và thời gian hiệu lực; trả lời câu hỏi upstream/downstream, single point of failure và blast radius.
6. Đặt quy trình đồng bộ, phát hiện tài nguyên mới/mất, cấu hình lệch, thiếu owner, tài nguyên có chi phí nhưng không có service sử dụng; quản lý thay đổi và audit.
7. Thực hành dựng inventory và dependency map cho một dịch vụ trên Alibaba Cloud, kiểm tra độ chính xác và trình bày tác động của một thay đổi có kế hoạch.

**Tình huống xuyên suốt:** `orders-api` là ứng dụng Java/Spring Boot tiếp nhận đơn hàng qua ALB và chạy trong ACK. Ứng dụng lưu dữ liệu ở ApsaraDB RDS, lưu hóa đơn trong OSS và phát sự kiện qua một dịch vụ message queue. Tài nguyên được chia thành account `commerce-prod` và `commerce-staging`, có nhiều VPC/vSwitch và nhóm bảo mật. Đội cần lập một bản đồ giải thích điều gì xảy ra nếu thay route, đổi Security Group, nâng cấp RDS, chuyển vùng hoặc xoá tài nguyên "không thấy ai sử dụng".

## 2. Mô hình dữ liệu: đừng đồng nhất danh sách tài nguyên với bản đồ phụ thuộc

### 2.1. Năm tầng cần phân biệt

| Tầng | Đối tượng | Ví dụ | Câu hỏi |
| --- | --- | --- | --- |
| **Tổ chức/quyền** | Account, Resource Directory folder, RAM role, resource group | `commerce-prod`, `platform-team` | Ai có quyền và ai chịu trách nhiệm? |
| **Tài nguyên cloud** | VPC, vSwitch, ALB, ACK cluster, ECS, RDS, OSS, NAT Gateway | `vpc-prod`, `rds-orders` | Cấu hình và quan hệ hạ tầng nào đang tồn tại? |
| **Workload/application** | Kubernetes Deployment/Service, Java service, consumer, Function Compute | `orders-api`, `invoice-worker` | Dịch vụ nào chạy trên tài nguyên nào? |
| **Dữ liệu/phụ thuộc** | DB/schema, bucket/prefix, message topic, API bên ngoài | `orders_db`, `invoice-archive` | Thành phần nào đọc/ghi hoặc gọi dịch vụ nào? |
| **Nghiệp vụ/SLO** | Journey, business capability, owner, SLA/SLO, criticality | "Đặt hàng", "Xuất hóa đơn" | Sự cố ảnh hưởng người dùng nào và mức độ ra sao? |

Một tài nguyên **ECS** hoặc **Pod** là vật thể kỹ thuật; "Thanh toán" hoặc "Đặt hàng" là năng lực nghiệp vụ. **Configuration item (CI)** có thể là cả hai, miễn có identity, owner, lifecycle và quan hệ được quản trị. Không nên chỉ đưa resource do cloud cung cấp vào CMDB rồi bỏ qua service logic, bởi tác động tới khách hàng nằm ở các tầng trên.

### 2.2. So sánh inventory với dependency graph

| Thuộc tính | Resource inventory | Dependency map |
| --- | --- | --- |
| Đơn vị | Bản ghi resource/CI | Node và edge (mối quan hệ) |
| Câu hỏi điển hình | "Có bao nhiêu RDS prod trong region này?" | "Nếu RDS này ngừng, API nào mất chức năng?" |
| Định danh | Account + region + type + resource ID | Hai định danh node + relation type + ngữ cảnh |
| Nguồn | Resource Center, Cloud Config, API dịch vụ, tags | Quan hệ cloud, topology ứng dụng, IaC, telemetry, khai báo ownership |
| Thời gian | Thời điểm resource được quan sát | Thời điểm quan hệ có hiệu lực và bằng chứng được cập nhật |
| Rủi ro | Tài nguyên thiếu owner, inventory trễ, resource bị xóa | Edge thiếu/sai chiều, quan hệ tạm thời, suy luận sai blast radius |

**Một danh sách tài nguyên đầy đủ vẫn chưa đủ để kết luận có phụ thuộc.** Chẳng hạn một RDS instance tồn tại cùng VPC với một ECS instance, nhưng không nhất thiết ECS đang sử dụng RDS. Phải có thông tin kết nối, cấu hình ứng dụng, query/tracing hoặc owner xác nhận mới tạo edge `DEPENDS_ON` có cơ sở.

## 3. Kiến trúc thu thập inventory trên Alibaba Cloud

### 3.1. Nguồn dữ liệu và trách nhiệm

| Nguồn | Giá trị chủ yếu | Điểm cần xác minh |
| --- | --- | --- |
| **Resource Center** | Tìm kiếm tài nguyên theo sản phẩm, region, resource type, ID, name, tags; xem resource liên quan trong phạm vi hỗ trợ | Loại tài nguyên/quan hệ được hỗ trợ, quyền cross-account và độ trễ đồng bộ |
| **Resource Directory** | Sơ đồ nhiều account/folder, ranh giới quản trị, kiểm soát quyền và chi phí | Account management/delegated administrator, account ID và đơn vị sở hữu |
| **Resource Group** | Phân nhóm tài nguyên trong một account theo ứng dụng, team hoặc dự án | Không phải mọi loại resource hỗ trợ resource group; group không đồng nghĩa application dependency |
| **Tags và Tag Policies** | Nhãn owner/service/environment/cost center, chuẩn hóa thuộc tính và quản trị tính tuân thủ | Tag có thể thiếu, sai chính tả hoặc thay đổi; policy chỉ tác động trong phạm vi được hỗ trợ |
| **Cloud Config** | Inventory cấu hình, thay đổi cấu hình/quan hệ, compliance, related resources | Chỉ những resource types/relationships trong monitoring scope; bản ghi từ lúc bật |
| **ActionTrail** | Lịch sử ai đã tạo/sửa/xóa qua console/OpenAPI/SDK | Dùng điều tra actor/change, không tự mô tả mọi dependency runtime |
| **ARMS Application Monitoring** | Topology cuộc gọi giữa các service đã instrument, latency/error và dependency ngoài | Phụ thuộc vào việc gắn probe, lưu lượng, cửa sổ quan sát; không thấy edge chưa có traffic |
| **ACK/Kubernetes API** | Namespace, Deployment, Service, Ingress, Pod, PVC, ownerReferences, config | Pod IDs ngắn hạn; cần mô hình workload logic thay vì lấy Pod làm owner |
| **ALB/ECS/VPC/RDS/OSS APIs** | Cấu hình thực tế backend/server group, ENI/route, DB endpoint, bucket policy | Cần quyền read, phân trang, xét region và dependency theo thiết kế |
| **ROS/Terraform/CI-CD** | Resource khai báo, outputs, commit, dự kiến triển khai | "Declared" khác "Observed"; có thể drift hoặc tài nguyên ngoài IaC |
| **Billing/Cost Management** | Chi phí và phân bổ theo account, sản phẩm, tag, thời gian | Chi phí có độ trễ, không đồng nhất với lượng traffic hoặc dependency |
| **Tài liệu kiến trúc/owner** | Business capability, data criticality, RTO/RPO, dependency chưa lộ trong log | Cần review định kỳ, có người xác nhận |

Không có một dịch vụ tự động duy nhất trả về **toàn bộ** cấu trúc hạ tầng và luồng phụ thuộc nghiệp vụ. Resource Center và Cloud Config đóng vai trò nền tảng khám phá, trong khi edge ứng dụng và nghiệp vụ cần bổ sung từ runtime, manifest và chủ sở hữu dịch vụ.

### 3.2. Đường đi dữ liệu gợi ý

~~~mermaid
flowchart TD
    RD["Resource Directory: account/folder"] --> INV["Resource inventory / CMDB"]
    RC["Resource Center: IDs, tags, related resources"] --> INV
    CC["Cloud Config: configuration + relationship history"] --> INV
    API["ACK/ALB/VPC/RDS/OSS APIs"] --> INV
    IAC["ROS/Terraform + Git manifests"] --> INV
    AT["ActionTrail: management events"] --> ENR["Change enrichment"]
    ARMS["ARMS traces + application topology"] --> ENR
    INV --> G["Normalized resource nodes + typed edges"]
    ENR --> G
    G --> MAP["Dependency map + impact queries"]
    MAP --> CAB["Change review / incident triage"]
    MAP --> COST["Owner, idle resources, costs"]
    CAB --> QA["Verify and correct inventory"]
    QA --> INV
~~~

Sơ đồ mô tả **kiến trúc logic**. Việc lấy dữ liệu từ từng nguồn cần API/SDK, quyền RAM và pipeline riêng; mũi tên không có nghĩa các dịch vụ tự động gửi về cùng một CMDB. Với một hệ thống nhỏ, có thể bắt đầu bằng export + tệp CSV/JSON được version hóa rồi nâng cấp lên database/graph store khi số lượng tài nguyên đủ lớn.

## 4. Resource Center, Resource Directory và Cloud Config dùng thế nào?

### 4.1. Resource Directory: xác định phạm vi tài khoản

**Resource Directory (RD)** tổ chức nhiều Alibaba Cloud accounts thành cấu trúc folder/account nhằm quản lý tập trung quyền, billing và tài nguyên. Trước khi lập inventory, chốt danh sách account đang hoạt động, mục đích từng account và vùng được phép triển khai.

Ví dụ:

~~~text
Commerce Resource Directory
  |- platform-shared
  |    |- networking-account
  |    |- audit-logging-account
  |- commerce-production
  |    |- orders-prod-account
  |    |- payments-prod-account
  |- commerce-nonproduction
       |- commerce-staging-account
       |- commerce-dev-account
~~~

Đây là **cấu trúc minh họa**, không phải cấu hình thực được khai báo bằng ROS. Với nhiều account, Resource Center chỉ hiển thị tài nguyên hiện tại theo quyền trong account; muốn **cross-account resource search** phải bật tính năng này ở management/delegated administrator và có service-linked roles/quyền theo hướng dẫn. Không suy ra một RAM user trong account con tự thấy tất cả resource của tổ chức.

### 4.2. Resource Center: khám phá và xuất danh sách

Tại **Resource Management → Resource Center → Resource Search**, có thể lọc theo sản phẩm, region, resource type, ID, name hoặc tags. Khi quản lý nhiều tài khoản, dùng **Cross-account Resource Search** nếu đã bật và có quyền. Resource Center cũng có tab **Related Resources** trên những loại resource được hỗ trợ.

Các bước vận hành:

1. Xác định **snapshot scope**: account/folder, region, loại resource và quyền read.
2. Tìm tất cả tài nguyên trong scope; dùng bộ lọc/tag để phân đoạn nhưng **không chỉ lấy resource có tag**, bởi tài nguyên thiếu tag thường cần quan tâm nhất.
3. Lưu resource ID, tên, loại, account, region, resource group, tags và trạng thái (nếu có) cùng `discovered_at`.
4. Vào chi tiết resource, kiểm tra **Related Resources**; ghi edge có provenance thay vì tự suy ra từ tên tương tự.
5. Export danh sách hoặc lấy dữ liệu qua API/SDK khi pipeline đủ trưởng thành; áp dụng phân trang, rate limit và kiểm tra lần quét có hoàn tất.
6. Đối chiếu với resource list của dịch vụ đích, vì một số loại resource/quan hệ chưa được Resource Center hỗ trợ hoặc chưa đồng bộ.

**Resource Center chỉ cung cấp tìm kiếm và quan sát tài nguyên**, không phải nút xóa mọi resource trực tiếp. Khi dọn tài nguyên chưa dùng, phải mở dịch vụ sở hữu (ECS, RDS, v.v.), xác minh phụ thuộc, backup và quyền phê duyệt trước.

### 4.3. Cloud Config: cấu hình và lịch sử quan hệ

**Cloud Config** ghi nhận thông tin tài nguyên và những thay đổi cấu hình/quan hệ của các resource types được hỗ trợ. Sau khi kích hoạt và chọn monitoring scope, Cloud Config cung cấp **Global Resources**, trang chi tiết, **Related Resources**, **Historical Configuration Changes** và kết quả compliance rules.

Theo tài liệu Cloud Config hiện hành, việc kiểm tra cấu hình và quan hệ được thực hiện theo chu kỳ khoảng **10 phút**; lịch sử cấu hình được giữ **10 năm theo mặc định** trong phạm vi chức năng. Hai giới hạn cần nhớ:

- Resource đã tồn tại trước khi bật Cloud Config: lịch sử của nó bắt đầu **từ thời điểm kích hoạt**, không tự tái tạo toàn bộ quá khứ.
- Thay đổi rồi hoàn nguyên trong cùng cửa sổ kiểm tra có thể **không tạo node lịch sử**; ActionTrail có thể bổ sung audit cho hoạt động quản trị trong phạm vi event được ghi.

Tại **Cloud Config → Resources → Global Resources**, tìm resource ID, mở **Related Resources** để xem các mối quan hệ được hỗ trợ; vào **Historical Configuration Changes** để so sánh trước/sau và xem liên kết ActionTrail tương ứng.

Đừng mặc định rằng một resource `NOT_CHECKED` hoặc không thấy quan hệ có nghĩa nó không phụ thuộc gì. **"Không được hỗ trợ/không thu thập" là lỗ hổng quan sát**, không phải bằng chứng "không có quan hệ".

### 4.4. Tags và tag policies: gắn ngữ cảnh vận hành

Đề xuất bộ tag tối thiểu, thống nhất kiểu chữ và giá trị:

| Tag | Ví dụ | Mục đích | Quy tắc |
| --- | --- | --- | --- |
| `environment` | `production` | Phân biệt production/staging/dev | Enum có kiểm soát, không lẫn `prod`/`prd` |
| `application` | `orders-api` | Gắn resource với một hệ ứng dụng | Trùng tên canonical service trong CMDB |
| `owner_team` | `commerce-platform` | Đội chịu trách nhiệm kỹ thuật | Mã team còn hoạt động, có contact |
| `business_service` | `order-processing` | Liên kết năng lực kinh doanh | Một service có thể nhiều resource/đội |
| `cost_center` | `commerce-ops` | Phân bổ chi phí | Quy định từ bộ phận tài chính |
| `data_class` | `confidential` | Quyết định quyền và retention | Enum theo data classification nội bộ |
| `criticality` | `tier-1` | Sắp ưu tiên xử lý sự cố/thay đổi | Không dùng thay SLO |
| `managed_by` | `ros` hoặc `terraform` | Xác định đường thay đổi đúng | Gắn link stack/state vào CMDB |
| `lifecycle` | `active` / `decommissioning` | Quản lý vòng đời và cleanup | Thay bằng workflow được phê duyệt |

Đây là **quy ước tag đề xuất**, không phải tên bắt buộc của Alibaba Cloud. Không phải mọi loại resource cho phép gắn cùng một tập tag; với đối tượng runtime không hỗ trợ tags cloud, cần ánh xạ qua labels của Kubernetes hoặc metadata CMDB.

**Tag Policy** giúp chuẩn hóa cấu trúc/giá trị tag trong phạm vi hỗ trợ, có thể bao gồm chế độ chặn tạo resource không tuân thủ khi được bật/config phù hợp. Không coi tag policy là phép bảo đảm mọi tài nguyên đều đã có owner đúng: cần đo missing tags và xác minh owner thật.

## 5. Thiết kế schema inventory có thể hợp nhất dữ liệu

### 5.1. Định danh resource không được dựa vào tên

Tên `orders-db` có thể xuất hiện trong nhiều account, region và môi trường. Với cloud resource, dùng **composite key**:

~~~text
cloud = alibaba
account_id + region_id + resource_type + physical_resource_id
~~~

Ví dụ:

~~~text
alibaba/commerce-prod/ap-southeast-1/ALIYUN::RDS::DBInstance/rm-example-01
~~~

Trong hệ thống thật, `account_id` thường là định danh numeric/symbol được cấp; chuỗi `commerce-prod` ở đây chỉ là alias để tài liệu dễ đọc. Một số loại tài nguyên **global** hoặc không có region ID giống resource thông thường, cần quy ước `global` thay vì suy đoán region. Nếu dùng ARN/CRN chính thức của từng dịch vụ, lưu nguyên định danh nguồn và ánh xạ thành key CMDB nội bộ.

Không dùng **resource name** làm khóa duy nhất. Khi name thay đổi, giữ nguyên resource identity; khi tài nguyên bị replace và có physical ID mới, tạo node mới kèm `REPLACED_BY`/change event, tránh chỉnh ID cũ làm mất lịch sử.

### 5.2. Bản ghi inventory mẫu

~~~json
{
  "schema_version": 1,
  "asset_key": "alibaba/commerce-prod/ap-southeast-1/ALIYUN::RDS::DBInstance/rm-example-01",
  "cloud": "alibaba",
  "account_alias": "commerce-prod",
  "account_id": "example-account-id",
  "region_id": "ap-southeast-1",
  "resource_type": "ALIYUN::RDS::DBInstance",
  "resource_id": "rm-example-01",
  "resource_name": "orders-db",
  "environment": "production",
  "resource_group_id": "rg-example-01",
  "tags": {
    "application": "orders-api",
    "owner_team": "commerce-platform",
    "cost_center": "commerce-ops",
    "data_class": "confidential",
    "managed_by": "ros"
  },
  "lifecycle_state": "active",
  "provider_status": "Running",
  "criticality": "tier-1",
  "technical_owner": "commerce-platform",
  "business_owner": "order-operations",
  "iac_ref": "ros-stack/shop-prod-data@revision-18",
  "source_systems": ["resource-center", "cloud-config", "rds-api"],
  "first_seen_at": "2026-11-01T00:00:00Z",
  "last_seen_at": "2026-11-29T06:00:00Z",
  "last_reconciled_at": "2026-11-29T06:10:00Z",
  "inventory_state": "observed",
  "confidence": "high"
}
~~~

Đây là **schema JSON nội bộ**, không phải định dạng trả về của Resource Center hoặc Cloud Config. Các giá trị ID là giả lập. Những trường bổ sung có thể gồm `availability_zone`, `billing_model`, `created_at`, `deleted_at`, `quota_class`, `public_exposure`, `backup_policy`, `rto_minutes` và `rpo_minutes` nếu phù hợp.

Tách ít nhất ba trạng thái:

- **`provider_status`:** Trạng thái cloud service trả về, ví dụ Running, Stopped, Available. Mỗi sản phẩm có enum khác.
- **`lifecycle_state`:** Quy trình quản lý nội bộ: planned, active, decommissioning, retired.
- **`inventory_state`:** Mức quan sát: observed, missing, stale, deleted-confirmed, unsupported.

Không nên đồng nhất "không tìm thấy hôm nay" với "đã bị xóa". API có thể trả danh sách thiếu do permission, pagination, outage hoặc chưa đồng bộ dữ liệu.

### 5.3. Trường sở hữu (ownership) quan trọng không kém CPU và ID

Một bản ghi chuẩn nên có:

- `technical_owner`: team chịu trách nhiệm sửa lỗi và thay cấu hình.
- `business_owner`: người/đơn vị chấp nhận rủi ro nghiệp vụ và chi phí.
- `oncall_route`: kênh tiếp nhận sự cố, không chỉ một người duy nhất.
- `service_tier` hoặc `criticality`: mức ảnh hưởng và yêu cầu đánh giá thay đổi.
- `source_of_truth`: nơi quyết định thay đổi hợp lệ (ROS Git, Terraform state, ACK GitOps, tài liệu vận hành).
- `approval_policy`: ai được phê duyệt update/delete/replace trong môi trường tương ứng.
- `last_verified_by` và `last_verified_at` cho các thuộc tính không lấy tự động được.

Với resource không có owner rõ, tạo trạng thái **unowned**, giao đội quản trị triage và đặt SLA gán owner. Tránh tự mặc định mọi tài nguyên không có tag owner là "không sử dụng".

## 6. Thiết kế dependency graph có hướng và có bằng chứng

### 6.1. Quan hệ khác nhau có ý nghĩa khác nhau

| Relation type đề xuất | Chiều đọc | Ví dụ | Có nên suy ra failure propagation ngay? |
| --- | --- | --- | --- |
| `RESIDES_IN` | Tài nguyên nằm trong phạm vi khác | vSwitch → VPC, ECS → vSwitch | Có liên hệ hạ tầng, nhưng vẫn cần hiểu cơ chế lỗi |
| `ATTACHED_TO` | Resource liên kết vào resource khác | ENI → ECS, disk → ECS | Có thể ảnh hưởng khi detach/thay |
| `ROUTES_TO` | Bộ định tuyến chuyển traffic tới đích | ALB server group → backend | Có, theo backend thực được cấu hình |
| `CALLS` | Một ứng dụng gọi dịch vụ khác | orders-api → inventory-api | Phụ thuộc runtime, có thể có retry/fallback |
| `READS_FROM` / `WRITES_TO` | Service truy cập kho dữ liệu | orders-api → orders RDS | Thường tác động dữ liệu; cần đánh giá chế độ degradations |
| `PUBLISHES_TO` / `CONSUMES_FROM` | Workload dùng topic/queue | orders-api → order-events | Có thể bất đồng bộ, ảnh hưởng có độ trễ |
| `MANAGED_BY` | Resource chịu quản lý của control plane/IaC | ACK Deployment → Argo CD Application | Để tìm đúng đường thay đổi, không tự là traffic dependency |
| `OWNED_BY` | Resource/service thuộc team | orders-api → commerce-platform | Quan hệ trách nhiệm, không phải mạng |
| `IMPLEMENTS` | Ứng dụng phục vụ business capability | orders-api → order-processing | Dùng cho impact kinh doanh |
| `REPLACED_BY` | Resource cũ đã được thay vật lý | vSwitch cũ → vSwitch mới | Quan hệ lịch sử, không còn traffic nếu cutover xong |

**Chiều edge là hợp đồng cần thống nhất.** Trong bài này, edge `A DEPENDS_ON B` nghĩa là **A bị ảnh hưởng nếu B không hoạt động** (trừ khi có fallback/độ dự phòng). Khi một RDS instance lỗi, cần tìm **ngược chiều** edge `DEPENDS_ON` để thấy những service có khả năng bị ảnh hưởng. Với edge `ROUTES_TO`, phải biết routing weight, trạng thái backend và thời gian hiệu lực.

### 6.2. Edge record có provenance và thời gian hiệu lực

~~~json
{
  "schema_version": 1,
  "edge_id": "edge-orders-to-db-001",
  "from_asset_key": "service/commerce-prod/orders-api",
  "to_asset_key": "alibaba/commerce-prod/ap-southeast-1/ALIYUN::RDS::DBInstance/rm-example-01",
  "relation_type": "DEPENDS_ON",
  "dependency_mode": "synchronous",
  "criticality": "critical",
  "failure_behavior": "requests-fail",
  "source": "arms-trace-and-owner-review",
  "evidence_ref": "trace-sample/2026-11-29/orders-db",
  "confidence": "high",
  "first_observed_at": "2026-11-15T02:00:00Z",
  "last_observed_at": "2026-11-29T06:00:00Z",
  "valid_from": "2026-11-15T02:00:00Z",
  "valid_to": null,
  "reviewed_by": "commerce-platform"
}
~~~

Đây là schema nội bộ để dạy khái niệm. **`last_observed_at` khác `valid_to`:** không có trace trong 30 phút không có nghĩa phụ thuộc đã chấm dứt. Một dependency theo sự kiện định kỳ cuối tháng có thể im lặng hầu hết thời gian nhưng vẫn rất quan trọng.

### 6.3. Ví dụ bản đồ phụ thuộc của ứng dụng

~~~mermaid
flowchart LR
    User["Khách hàng"] --> ALB["ALB: commerce-public"]
    ALB --> Ingress["ACK Ingress/Service"]
    Ingress --> Orders["orders-api Deployment (Java)"]
    Orders --> DB["RDS: orders-db"]
    Orders --> OSS["OSS: invoice-bucket"]
    Orders --> MQ["Message queue: order-events"]
    Orders --> Auth["auth-api"]
    Orders -. "runs on" .-> ACK["ACK cluster"]
    ACK -. "network" .-> VSW["vSwitch / VPC"]
    DB -. "network" .-> VSW
    ALB -. "network" .-> VSW
    Orders -. "owned by" .-> Team["commerce-platform"]
    Orders -. "implements" .-> Business["Đặt hàng"]
~~~

Đồ thị này là **bản đồ minh họa**. Một ACK service có thể đi qua Ingress, Service, EndpointSlice, Pod và node; đường từ ALB đến Pod thực tế còn phụ thuộc loại backend và controller của ACK/ALB. Tài nguyên OSS thường không "nằm trong vSwitch" theo cùng nghĩa với ECS; truy cập OSS có thể qua private endpoint hoặc Internet, cần tách cấu hình network thực tế khi phân tích lỗi.

### 6.4. Không phải mọi edge đều là phụ thuộc bắt buộc

Một quan hệ cần ghi thêm:

- **Bắt buộc hay tùy chọn?** Orders có thể tiếp tục tiếp nhận đơn khi hệ thống gửi email lỗi.
- **Đồng bộ hay bất đồng bộ?** Queue backlog có thể làm trễ xử lý nhưng không gây HTTP lỗi tức thì.
- **Độ dự phòng:** Service gọi hai DB replicas, multi-zone RDS, ALB có nhiều backend; một node hỏng không đồng nghĩa cả service hỏng.
- **Có fallback/circuit breaker không?** Dependency tồn tại nhưng outage có thể chỉ làm mất một tính năng.
- **Phụ thuộc đọc hay ghi?** Read cache fail có thể fallback DB, write DB fail có thể không thể đặt hàng.
- **Thời gian hiệu lực:** Traffic splitting, canary và cutover có thể thay đổi edge trong thời gian ngắn.

Đừng tạo một cạnh `depends_on` mạnh chỉ vì hai resource dùng chung resource group/tag. Những thông tin đó thường tạo edge **liên quan về tổ chức**, chưa chứng minh failure propagation.

## 7. Thu thập bản đồ phụ thuộc từ hạ tầng và ứng dụng

### 7.1. Edge hạ tầng từ Resource Center/Cloud Config

Bắt đầu với các liên kết được dịch vụ cung cấp:

1. Từ Resource Center, xem resource detail → **Related Resources** với loại resource đang được hỗ trợ.
2. Trong Cloud Config, mở **Related Resources** và lịch sử thay đổi quan hệ để thấy khi nào edge xuất hiện/mất đi.
3. Bổ sung bằng API từ từng sản phẩm: ALB server group/backend, ECS ENI/vSwitch, RDS connection/network, VPC route và các đối tượng ACK.
4. Gắn `source=cloud-config` hoặc `source=service-api`, lấy thời gian/scope và đánh dấu `confidence` dựa vào chất lượng nguồn.
5. Nếu Cloud Config chưa hỗ trợ quan hệ, không tự lấp bằng edge giả; mở task bổ sung từ nguồn chuyên biệt hoặc xác nhận của owner.

Ví dụ, quan hệ **ECS thuộc vSwitch** là cạnh kỹ thuật có thể kiểm tra. **ACK Deployment gọi RDS** thường phải lấy thêm từ config/trace/owner, vì "cùng VPC" chưa đủ chứng minh.

### 7.2. Edge ứng dụng từ ARMS và OpenTelemetry

**ARMS Application Monitoring** có **Application Topology** để hiển thị quan hệ gọi giữa các dịch vụ được instrument trong khoảng thời gian chọn. Có thể thấy request count, latency, error và một số dependency như database, message queue, external service. Với Java/Spring Boot, agent/tracing phù hợp giúp quan sát client/server spans.

Các bước:

1. Cài probe/SDK được sản phẩm hỗ trợ và quy định mức sampling, bảo vệ dữ liệu.
2. Chọn region/application và khoảng thời gian có traffic đại diện.
3. Xem Application Topology và dependencies; lấy cặp service→service, loại call, số request, error rate.
4. Chuẩn hóa service name thành CMDB canonical ID; đồng nhất môi trường và namespace để tránh nhầm `orders-api` của staging/prod.
5. Liên kết endpoint/database host với resource ID cloud bằng mapping có kiểm chứng; không dựa mỗi hostname có thể tái sử dụng.
6. Bổ sung edge do owner khai báo cho nightly job, cold paths, disaster-recovery link hoặc luồng chưa có traffic.

**Lỗ hổng quan sát:** Trace không xuất hiện khi traffic thấp, sampling loại bỏ request, ứng dụng chưa được instrument hoặc có giao tiếp bất đồng bộ không liên kết trace. Đánh dấu `observed` hoặc `declared` và review thay vì tự xóa edge cũ chỉ vì không thấy span mới.

### 7.3. Kubernetes là động, nên gắn dependency ở lớp ổn định

Trong ACK, Pod thường bị tạo/xóa khi rolling update, autoscaling hoặc node thay thế. Với CMDB dài hạn, node chủ yếu nên là:

- Cluster/namespace và Workload logic (Deployment, StatefulSet, DaemonSet, Job/CronJob).
- Service/Ingress/Gateway và route quan trọng.
- PersistentVolumeClaim/PV hoặc storage dependency.
- Namespace/team owner, image digest/release và external service.
- Pod/Node/EndpointSnapshot là **evidence runtime có thời hạn**, không là owner chính.

Ví dụ `orders-api Deployment` luôn là một CI logic, trong khi các Pod `orders-api-abc123-...` là instance tạm; chúng thuộc về Deployment qua ownerReferences/selector và có thể thay liên tục.

### 7.4. Từ IaC/GitOps đến dependency map

**ROS template**, Terraform state và GitOps manifests cho biết **desired state**: resource được dự kiến tạo và phụ thuộc khai báo. Kết quả thực tế có thể khác do drift, thao tác ngoài Git hoặc rollout lỗi.

Nên lưu song song:

~~~text
desired: resource/edge từ ROS, Terraform, GitOps
observed: resource/edge từ Resource Center, Cloud Config, ARMS, service API
effective: edge đã hợp nhất và xác minh, có nguồn và độ tin cậy
~~~

Khi `desired` có nhưng `observed` không thấy, kết quả có thể là deployment chưa xong, API không hỗ trợ, permission lỗi hoặc resource đã bị xóa. Chưa đủ bằng chứng để tự động tạo lại hoặc xóa mọi cấu hình.

## 8. Pipeline đồng bộ và đối soát dữ liệu

Một hệ thống inventory sống cần biết khi nào **thêm**, **cập nhật**, **báo mất**, **xóa đã xác minh** và **thay thế** node. Chỉ chạy export một lần rồi lưu Excel sẽ nhanh chóng lỗi thời.

### 8.1. Hai luồng bổ sung nhau

- **Full snapshot** theo lịch, ví dụ hằng ngày hoặc vài giờ: phân trang toàn bộ scope, đồng bộ các resource IDs, cấu hình cơ bản, tags và nguồn; dùng để khắc phục việc bỏ sót event.
- **Change/event stream**: dùng ActionTrail/Cloud Config/EventBridge khi có sự kiện thích hợp để đánh dấu resource "cần làm mới", rồi hỏi API nguồn. Event có thể đến trễ, trùng hoặc thiếu; tránh dùng event làm nguồn duy nhất của trạng thái hiện tại.

Theo tài liệu, Resource Center có độ trễ đồng bộ nhất định, Cloud Config kiểm tra theo chu kỳ; **không tuyên bố inventory hoàn toàn real-time** nếu chưa đo end-to-end theo hệ thực tế.

### 8.2. Quy trình reconcile

~~~mermaid
flowchart TD
    T["Schedule / change event"] --> F["Fetch sources with scoped read permissions"]
    F --> V{"Fetch complete? pagination/quota/regions"}
    V -- "Không" --> X["Đánh dấu scan incomplete; retry có giới hạn"]
    V -- "Có" --> N["Normalize IDs, tags, lifecycle"]
    N --> D["Deduplicate + source priority"]
    D --> E["Update nodes and edges"]
    E --> C{"Resource missing from full scan?"}
    C -- "Có" --> Q["Mark missing; verify with provider API"]
    Q --> Z{"Deleted confirmed?"}
    Z -- "Có" --> R["Retire node + close edges, preserve history"]
    Z -- "Không" --> K["Keep stale + raise coverage/permission issue"]
    C -- "Không" --> M["Compare desired vs observed"]
    R --> M
    K --> M
    M --> A["Publish inventory freshness/quality metrics"]
~~~

Quy trình nên **idempotent**: cùng một snapshot/event được xử lý lại không tạo bản sao node/edge. Nếu nguồn hỗ trợ pagination cursor, xử lý đến hết; lưu `scan_id`, số trang, số record, khoảng thời gian, lỗi API và các scope chưa hoàn thành.

### 8.3. Xử lý mâu thuẫn giữa các nguồn

Ví dụ `owner_team` ở cloud tag là `legacy-team` nhưng deployment repo và dịch vụ trực hiện là `commerce-platform`. Cần chính sách **field-level source priority**, không chỉ lấy bản ghi nào đến sau:

| Trường | Nguồn ưu tiên thường phù hợp | Khi mâu thuẫn |
| --- | --- | --- |
| Resource ID, type, region | Resource API/Resource Center | Giữ định danh nguồn, kiểm tra account/scope |
| Cấu hình cloud hiện tại | Service API và Cloud Config theo thời điểm | Lưu cả snapshot và quan sát thời gian |
| Git desired config | ROS/Terraform/Argo CD repo | Đánh dấu drift nếu resource thật khác |
| Technical owner | Service catalog/approved CMDB + owner review | Tạo task xác minh, không ghi đè owner âm thầm |
| Business owner/criticality | Business/service catalog có người duyệt | Không tự suy từ số request hoặc chi phí |
| Application call edge | ARMS/tracing + config + owner | Gắn confidence/evidence, biết lúc edge mới được quan sát |
| Network relation | Resource Center/Cloud Config/service API | Chỉ tạo loại edge tương ứng đã được chứng minh |
| Cost center | Tag chính thức + dữ liệu billing | Kiểm tra chi phí không phân bổ được |

Dùng quy tắc "last write wins" trên mọi trường dễ làm mất owner đúng hoặc che thay đổi cấu hình do người vận hành. Lưu `source` và `observed_at` trên cả field/edge quan trọng để giải quyết tranh chấp.

### 8.4. Không xoá dữ liệu lịch sử khi resource biến mất

Khi resource bị delete thật:

1. Đánh dấu trạng thái `deleted-confirmed` và `deleted_at`, giữ lại resource key lịch sử.
2. Đóng hiệu lực những edge gắn với resource, **không xóa sạch event/relationship timeline**.
3. Liên kết ActionTrail event (nếu có), change ticket và người thao tác.
4. Kiểm tra có physical resource mới thay thế, cập nhật `REPLACED_BY`.
5. Gắn chủ sở hữu để điều tra chi phí còn sót, lưu trữ dữ liệu/backup, DNS/secret hoặc workload vẫn tham chiếu ID cũ.

Đây là yêu cầu thiết yếu cho **impact review sau thay đổi**: nếu chỉ thấy graph hiện tại, khó biết sự cố bắt đầu khi backend/route nào bị thay.

## 9. Phân tích tác động thay đổi (change impact analysis)

Một dependency map hữu ích phải trả lời được câu hỏi: **"Nếu tôi sửa, thay thế hoặc xóa tài nguyên X, hệ thống nào có thể chịu ảnh hưởng, và phải kiểm tra những gì?"**. Đây là bước quan trọng trước khi dùng ROS/Terraform, cập nhật ACK Deployment, thay Security Group hoặc thay cấu hình ALB/RDS.

### 9.1. Từ một resource tới đường đi nghiệp vụ

Ví dụ, yêu cầu nâng cấp `orders-db`:

~~~mermaid
flowchart RL
    DB["RDS orders-db"] --> O["orders-api"]
    O --> Checkout["Đặt hàng"]
    O --> History["Lịch sử đơn hàng"]
    O --> Billing["Xuất hóa đơn"]
    DB --> Report["reporting-job"]
    Report --> Finance["Báo cáo tài chính"]
~~~

Các mũi tên trong sơ đồ trên có nghĩa **"tài nguyên thay đổi có thể ảnh hưởng đến"**, tức là kết quả duyệt **ngược chiều** các edge `DEPENDS_ON` trong mô hình dữ liệu. Sơ đồ này không nói mọi đường đều ngừng hoạt động hoàn toàn: những thành phần có cache, replica hoặc cơ chế graceful degradation có thể giảm mức độ ảnh hưởng.

Phân tích đề xuất:

1. Lấy `asset_key`/resource ID chính xác của đối tượng thay đổi.
2. Tìm các node trực tiếp `DEPENDS_ON` nó, bao gồm workload, network path và data flow đã xác nhận.
3. Duyệt tiếp tới business capabilities với giới hạn độ sâu, xử lý cycle và không đi qua edge chỉ thể hiện `OWNED_BY`/`MANAGED_BY` như dependency runtime.
4. Gắn nhãn ảnh hưởng: đọc/ghi, đồng bộ/bất đồng bộ, khả năng dự phòng, traffic share, tier và RTO/RPO.
5. Kiểm tra những edge có độ tin cậy thấp, dữ liệu cũ hoặc thuộc vùng Cloud Config/ARMS chưa được giám sát.
6. Tra thay đổi trước đó và cấu hình thực tế: owner, giờ bảo trì, SLO, alert, backup, rollback strategy.
7. Chọn kế hoạch triển khai và danh sách smoke tests cho **các service bị ảnh hưởng thật**, không chỉ resource đích.

### 9.2. Truy vấn đồ thị minh họa

Nếu đội lưu dependency trong một graph database hỗ trợ **Cypher**, câu truy vấn khái niệm có thể như sau:

~~~cypher
// Định hướng: A -[:DEPENDS_ON]-> B nghĩa là A phụ thuộc B.
// Đổi ASSET_KEY_THAT_WILL_CHANGE thành khóa CMDB của resource thật.
MATCH path = (upstream)-[:DEPENDS_ON*1..5]->
             (changed {asset_key: "ASSET_KEY_THAT_WILL_CHANGE"})
RETURN DISTINCT upstream.asset_key, length(path) AS dependency_hops
ORDER BY dependency_hops
~~~

Đây là **truy vấn mẫu cho mô hình graph do đội tự xây**, không phải SQL/CLI có sẵn trong Resource Center, Cloud Config hoặc ARMS. Tùy graph store và version Cypher có thể cần cú pháp khác; khi dùng thật phải giới hạn cycle, depth, loại edge, thời gian hiệu lực và confidence. Nếu một node có nhiều đường đến tài nguyên đích, cần lấy đường rủi ro cao nhất hoặc hiển thị tất cả đường có ý nghĩa.

Pseudocode độc lập công cụ:

~~~text
impact(change_resource):
    impacted = []
    queue = [change_resource]
    visited = set()

    while queue not empty:
        current = pop(queue)
        if current in visited: continue
        add current to visited

        for edge in edges where edge.to == current:
            if edge.type not in FAILURE_DEPENDENCY_TYPES:
                continue
            if edge.expired_or_unverified:
                mark_for_review(edge)
            add edge.from to impacted
            push edge.from to queue

    enrich impacted with owner, criticality, SLO, fallback
    return impacted, evidence_gaps
~~~

Trong production, thuật toán phải phân biệt mức ảnh hưởng của edge: một backend ALB trong nhóm 10 backend không có cùng rủi ro với RDS duy nhất; một SLS Logstore phục vụ audit khác với thành phần đồng bộ của đường checkout. **Đồ thị đưa ra tập ứng viên chịu ảnh hưởng**, không tự đưa ra quyết định thay đổi mà không cần người review.

### 9.3. Ma trận thay đổi phổ biến

| Đối tượng dự kiến thay đổi | Bản đồ cần đi qua | Rủi ro/điều kiện kiểm tra | Smoke test sau thay đổi |
| --- | --- | --- | --- |
| **Security Group** | Rule → ENI/ECS/ACK node hoặc backend → application | Mất kết nối giữa ALB, Pod, RDS, egress; thay đổi quyền truy cập | API health từ ALB; DB connection; endpoint quan trọng |
| **vSwitch/VPC route** | Route → subnet/vSwitch → instances/ENIs → workloads | Mất đường tới RDS, OSS private endpoint, đối tác, NAT | Network reachability và luồng người dùng thật |
| **ALB server group** | ALB listener → rules → targets → ACK/ECS workload | Backend bị thiếu, weights sai, connection draining | 2xx/5xx, latency, tỷ lệ traffic backend |
| **ACK cluster/nodes** | Cluster → node pools → workloads/PVC → services | Thiếu capacity, pod eviction, zone failure | Ready/Available replicas, ingress và synthetic tests |
| **RDS** | DB → Java services, reporting jobs, batch/consumers | Schema/connection fail, failover, lag, dữ liệu/backup | Đọc/ghi giao dịch mẫu, migration checks, RPO/RTO |
| **OSS bucket/policy** | Bucket → uploader, downloader, backup, CDN/app links | Access denied hoặc public exposure, dữ liệu thiếu | Upload/download được phép, kiểm tra quyền |
| **RAM role/permission** | Role → service/workload/action API | Permission denied trên đường chạy CI/CD hoặc ứng dụng | STS/SDK gọi API cần thiết; audit event |
| **Message topic/queue** | Producer/consumer → topic → downstream | Backlog, mất event, consumer schema không tương thích | Publish/consume, DLQ, lag, idempotency |
| **EIP/NAT** | Public egress → VPC/subnets → jobs/services | Egress mất hoặc IP nguồn thay đổi làm đối tác từ chối | Kết nối đối tác, DNS/HTTPS và quota |

Đối với mỗi change ticket, thêm các edge chưa được instrument như "nhà cung cấp chỉ whitelist một egress IP" và đánh dấu **manual dependency**. Đừng ẩn những quan hệ này chỉ vì Resource Center/ARMS không tự thu thập.

### 9.4. Kịch bản thay đổi có nhiều phụ thuộc

Yêu cầu: "Thu hồi một Security Group rule đang mở cổng TCP 3306 giữa application và database".

- Inventory xác định đúng `sg-...`, account, region, ngày sửa gần nhất và team owner.
- Quan hệ cloud cho biết Security Group gắn với ECS/ENI nào; cần đối chiếu **chiều inbound/outbound**, protocol, CIDR và effective network policy.
- Dependency map cho thấy `orders-api` cần kết nối JDBC tới RDS, nhưng không chắc rule được sửa chính là rule hiện đang cho phép đường đi; phải kiểm chứng thực tế.
- Nếu đây là rule duy nhất cho traffic hợp lệ, xóa có thể gây lỗi checkout. Người review xác minh connection alternative, tạo rule thay thế có phạm vi tối thiểu trước khi bỏ rule cũ.
- Sau triển khai, kiểm tra synthetic order, JDBC connection pool, ALB 5xx và logs. Khi dấu hiệu xấu xuất hiện, áp dụng rollback network theo change ticket và quy trình quyền phù hợp.

Tác động ở đây không được suy ra từ "Security Group nằm cùng resource group với RDS" mà từ **quan hệ gắn resource + chính sách mạng hiệu lực + phụ thuộc ứng dụng**.

## 10. Sử dụng inventory để điều tra sự cố

### 10.1. Từ triệu chứng tới upstream dependency

Ví dụ lúc 13:05 `orders-api` tăng HTTP 5xx và timeouts. Quy trình:

1. Từ alert lấy `service=orders-api`, environment, account/region, release ID.
2. Tìm node service trong CMDB và duyệt các edge `DEPENDS_ON` tới RDS, message queue, auth-api, network route.
3. Đối chiếu biểu đồ ARMS Application Topology/traces: timeouts nằm trên DB call, external API hay nội bộ?
4. Tìm `CHANGE_EVENT`/ActionTrail/Cloud Config timeline trong 30 phút trước khi lỗi bắt đầu: RDS parameter, Security Group, deployment hoặc ALB route nào đã thay đổi?
5. Kiểm tra phạm vi: cùng dependency dùng bởi ứng dụng khác có lỗi không, và chúng có cùng account/zone/network path?
6. Tạo incident có giả thuyết và bằng chứng; ưu tiên khôi phục đường phục vụ khách hàng, không đồng nhất "gần nhau về thời gian" với quan hệ nhân quả.
7. Sau sự cố, cập nhật dependency map nếu phát hiện kết nối chưa có hoặc edge trước đó đã lỗi thời.

### 10.2. Timeline thay đổi cần lưu

~~~json
{
  "change_id": "CHG-20261129-042",
  "changed_asset_key": "alibaba/commerce-prod/ap-southeast-1/ALIYUN::ECS::SecurityGroup/sg-example",
  "change_type": "security_group_rule_update",
  "planned_start": "2026-11-29T06:00:00Z",
  "executed_at": "2026-11-29T06:03:12Z",
  "requester_team": "platform-networking",
  "approval_ref": "INTERNAL_APPROVAL_REF",
  "delivery_ref": "ros-stack/network-prod/operation-102",
  "audit_event_ref": "actiontrail-event-example",
  "impacted_services": ["orders-api", "invoice-worker"],
  "verification": {
    "synthetic_order": "passed",
    "db_connectivity": "passed",
    "error_rate_after": "within_slo"
  },
  "rollback_ref": "runbook/network-change-rollback",
  "status": "verified"
}
~~~

Đây là **phiếu thay đổi chuẩn hóa nội bộ**, không phải event JSON trực tiếp của ActionTrail hay API ROS. Với resource bị replace, ghi cả ID trước/sau và liên kết `REPLACED_BY`. Với thay đổi không nằm trong quy trình (out-of-band), vẫn tạo change record sau khi phát hiện để có lịch sử điều tra.

### 10.3. Runbook "tìm chủ sở hữu khi resource lỗi"

- Tra asset key từ ID chính xác trong alert/log.
- Tìm owner từ CMDB canonical service; nếu thiếu, dùng tags, resource group, ROS/Terraform state, last actor trong ActionTrail và cost center làm **gợi ý**, không tự coi một người thao tác gần nhất là owner.
- Từ edge `MANAGED_BY` tìm stack/IaC repository có quyền thay đổi.
- Từ edge `IMPLEMENTS` biết business service bị ảnh hưởng và kênh giao tiếp nội bộ.
- Nếu `owner_team` thiếu/xung đột, gán nhóm quản trị trung tâm và tạo task xác nhận. Không trì hoãn ứng phó P0 vì thiếu tag owner.

## 11. Dùng dependency map cho chi phí và vòng đời tài nguyên

Inventory là nền tảng FinOps nếu kết nối resource identity với tài khoản, tags, cost center và service usage. Tuy nhiên **không thấy request trong 24 giờ không chứng minh resource có thể xóa**: backup, DR, batch hằng tháng, tài nguyên dự phòng và mục tiêu compliance có thể ít traffic.

### 11.1. Dấu hiệu tài nguyên cần review

| Dấu hiệu | Dữ liệu cần thêm | Hành động thích hợp |
| --- | --- | --- |
| EIP không gắn resource trong khoảng thời gian dài | Resource Center/Service API, contract, dự phòng | Owner xác nhận trước khi release |
| ECS stopped lâu ngày | Billing, disk snapshots, mục đích DR, IAM | Xem lưu trữ vẫn phát phí; review lifecycle |
| Disk unattached | Owner, backup, dữ liệu nhạy cảm, ngày tách | Có thể snapshot/archive rồi xử lý theo policy |
| ALB có backend không healthy hoặc không traffic | Listener rules, kế hoạch blue/green, failover | Tìm service owner và đánh giá từng rule |
| Bucket OSS có dữ liệu cũ | Retention/legal hold, data class, consumer batch | Áp lifecycle/storage class phù hợp; không xóa vội |
| RDS ít kết nối | Job chạy theo kỳ, standby, RTO/RPO, hệ báo cáo | Kiểm tra giá trị nghiệp vụ, backup và lịch truy cập |
| Pod/Service không nhận request | CronJob, asynchronous consumer, staging preview | Xác minh mục tiêu workload và expected traffic |
| Resource không có tag owner | IaC repo, history, service graph, business catalog | Tạo ticket gán owner và cost center |

### 11.2. Lifecycle review có phê duyệt

1. Mark `candidate_for_review`; lưu bằng chứng chi phí/usage/graph và chủ sở hữu dự kiến.
2. Owner xác nhận resource không còn dependency hoặc sẽ có phương án thay thế.
3. Duyệt đường **reverse dependencies** đến các business services, cả quan hệ không quan sát được qua traffic thường ngày.
4. Chuẩn bị backup/export, giữ retention, phục hồi, IAM và DNS/route/secret changes nếu có.
5. Chuyển `active → decommissioning` với thời gian quan sát/thông báo.
6. Thực hiện disable hoặc cắt traffic an toàn nếu phù hợp, theo dõi phản ứng.
7. Release/xóa tài nguyên ở **dịch vụ sở hữu** hoặc qua IaC source of truth, xác nhận không còn phát phí và đóng lịch sử graph.
8. Cập nhật CMDB `retired/deleted-confirmed`; giữ lại event và cost record theo policy.

Không thực hiện bulk delete từ một bảng "không có edge" khi graph chưa đo được coverage. Một resource không có cạnh vì thiếu quyền ARMS/Cloud Config nguy hiểm hơn một resource thực sự không có consumer.

## 12. Chất lượng inventory và độ tin cậy của đồ thị

### 12.1. Định nghĩa chỉ số đo được

| Chỉ số | Công thức/định nghĩa | Cách sử dụng |
| --- | --- | --- |
| **Discovery coverage** | Số resource thuộc scope được phát hiện / tổng số resource theo nguồn đối chiếu đáng tin | Phát hiện API/resource type/region bị bỏ sót |
| **Ownership coverage** | Số active CI có owner được xác minh / tổng active CI | Xác định backlog gắn owner |
| **Tag compliance** | Số resource tuân thủ bộ tag trong loại hỗ trợ / tổng resource trong scope | Đánh giá hiệu quả Tag Policy |
| **Freshness** | Thời gian từ lần quan sát thành công gần nhất | Giám sát nguồn/pipeline trễ |
| **Edge provenance coverage** | Số edge có nguồn+evidence+timestamp / tổng edge | Tránh graph chỉ có quan hệ suy đoán |
| **Critical dependency coverage** | Số service tier-1 có dependencies được review / tổng service tier-1 | Ưu tiên đánh giá nguồn ảnh hưởng lớn |
| **Change-link coverage** | Số change được liên kết tới asset keys / tổng change hợp lệ | Đo mức dùng CMDB trong change management |
| **Orphan candidate review rate** | Số resource nghi không dùng đã được owner review / số resource nghi không dùng | Không biến nghi ngờ thành xóa tự động |
| **False dependency rate** | Số edge sai được phát hiện qua review / tổng edge đã review | Phân tích chất lượng thuật toán tương quan |
| **Incident impact accuracy** | % incident có tập service ảnh hưởng dự báo tương đối đúng | Hiệu chỉnh reverse traversal và context |

Các mẫu số phải giải thích rõ **scope và nguồn đối chiếu**. Không thể báo "100% coverage" nếu chưa đưa account/region/subscription hoặc loại resource chưa hỗ trợ vào danh mục gap. Với cloud resources chạy ngắn hạn, cân nhắc đo tại **cấp workload** hoặc snapshot theo thời gian thay vì yêu cầu từng Pod phải có owner thủ công.

### 12.2. Kiểm thử graph

**Kiểm thử cấu trúc:**

- Không có hai node active cùng asset key.
- Một edge phải tham chiếu tới hai node hợp lệ, hoặc có trạng thái `unresolved_external_endpoint` với giải thích.
- Không có node production thiếu account/region/type/owner critical trừ khi đã gắn finding có SLA.
- Không có edge trỏ tới resource đã delete mà chưa có `valid_to` hoặc quy định legacy dependency.
- Các relation types tuân thủ chiều đã thống nhất; `DEPENDS_ON` không tự đồng nhất với `OWNED_BY`.
- Edge quan trọng có nguồn, thời điểm và người review.

**Kiểm thử nghiệp vụ:**

- Đội orders xác nhận đường checkout có ALB, ACK, RDS và dependency cần thiết.
- Trong một sự cố DB giả lập, reverse traversal tìm đúng các services đang sử dụng DB.
- Thay đổi backend ALB ít traffic không bị đánh giá như thay RDS duy nhất nếu có khả năng dự phòng.
- Một service mới được deploy và có traffic sẽ được gán vào graph trong freshness SLO.
- Một resource đã bị xóa thật được đánh dấu deleted và không biến mất khỏi audit history.

### 12.3. Lập danh mục nguồn thiếu và độ trễ

Một bảng `coverage gaps` cần nêu:

~~~yaml
# Ví dụ metadata quản trị; không phải cấu hình native của Alibaba Cloud.
scope: commerce-production
snapshot_at: "2026-11-29T06:00:00Z"
sources:
  - name: resource-center
    state: healthy
    last_success_at: "2026-11-29T05:58:00Z"
  - name: cloud-config
    state: partially_supported
    missing_types: ["example-custom-dependency"]
  - name: arms-tracing
    state: partial
    uncovered_services: ["invoice-worker"]
  - name: account-commerce-legacy
    state: permission_denied
    owner: platform-security
completeness: incomplete
do_not_auto_delete_missing_resources: true
~~~

Đây là file mô tả nội bộ dùng trong thực hành; không phải format API của Resource Center/Cloud Config. **Một scan incomplete phải giữ cảnh báo coverage gap**, không được xử lý các tài nguyên không thấy thành "deleted".

## 13. Bảo mật, phân quyền và chi phí của inventory/CMDB

Inventory tập trung có thể tiết lộ cấu trúc VPC, endpoint nội bộ, quyền RAM, nhóm máy chạy ứng dụng, chủ sở hữu và dữ liệu nhạy cảm. Vì vậy bản đồ quan hệ cũng cần cơ chế bảo vệ.

1. **Least privilege:** Dùng RAM roles/STS và quyền chỉ đọc cho các API inventory; phân quyền theo account, region, loại resource. Tách người thu thập, người sửa metadata, người duyệt deletion và người xem thông tin bảo mật.
2. **Dữ liệu nhạy cảm:** Không lưu password, AccessKey, connection string kèm credential, secret value, private key hoặc raw request body trong graph. Dùng resource reference và liên kết tới hệ quản lý bí mật.
3. **Phân quyền hiển thị:** Đội ứng dụng xem phạm vi dịch vụ mình quản lý, SRE xem topology cần cho incident, security kiểm tra exposed paths, Finance xem cost center. Với cross-account cần chấp thuận và audit.
4. **Độ tin cậy nguồn:** Chỉ tin resource API theo quyền chính thức; kiểm tra JSON schema, pagination và rate limits. Không cho một tệp owner-contributed ghi đè field nhạy cảm như RAM policy thực tế.
5. **Audit thay đổi CMDB:** Ai sửa owner, criticality, relation type, confidence hay quyết định "safe to delete" phải có history và approval phù hợp.
6. **Retention:** Giữ lịch sử node/edge đủ cho điều tra change, nhưng đặt TTL cho raw telemetry/trace chứa dữ liệu cá nhân và dữ liệu hiển thị không cần thiết.
7. **Chi phí thu thập:** Resource Center/Cloud Config/ARMS, API calls, SLS, graph store, lưu ảnh chụp và các công cụ đồng bộ có chính sách phí khác nhau. Đo trước ingestion volume và storage retention.
8. **Giới hạn tải:** Full scan cần pagination, concurrency/rate limit, exponential backoff, retry có giới hạn; tránh tự tạo API throttling hoặc làm tăng chi phí observability.
9. **Chống tác động vô tình:** Chạy inventory ở chế độ **read-only**; chức năng delete/modify tài nguyên phải đi qua quy trình thay đổi riêng, không gắn nút xóa trực tiếp vào đồ thị cho người xem.
10. **Sự cố hệ CMDB:** Nếu graph store lỗi, vẫn có thể tra console Resource Center/Cloud Config/ActionTrail; thiết kế backup dữ liệu và export gần đây, tránh phụ thuộc độc nhất vào CMDB khi incident.

## 14. Lộ trình triển khai inventory cho một nhóm phát triển

Không nhất thiết mua/triển khai graph database ngay từ ngày đầu. Một kế hoạch nhiều giai đoạn có thể đánh giá được:

| Giai đoạn | Phạm vi | Output | Điểm kiểm chứng |
| --- | --- | --- | --- |
| **1. Scope & ownership** | Account/region, tier-1 services, owner, tag chuẩn | Danh sách scope và service catalog | Không có account quan trọng bị bỏ sót |
| **2. Resource discovery** | Resource Center, Cloud Config, API read-only | Snapshot inventory chuẩn hóa | IDs đúng, tags/owners đủ, có freshness |
| **3. Cloud relationships** | VPC/vSwitch/ECS/ACK/ALB/RDS/OSS | Các edge hạ tầng có chứng cứ | Quan hệ phù hợp console/API nguồn |
| **4. Application dependencies** | ARMS tracing, GitOps/IaC, owner review | Edge calls/reads/writes/implements | Đường đặt hàng và báo cáo được xác nhận |
| **5. Change & incident integration** | ActionTrail, change tickets, alerts | Impact preview và incident context | Diễn tập thay DB/SG tìm đúng business impact |
| **6. Continuous governance** | Scan schedule, tag policy, quality dashboard | SLA cho freshness, owner và edge coverage | Không tạo delete false positive do nguồn thiếu |

Trong mỗi giai đoạn, nên **tập trung dịch vụ quan trọng trước**, sau đó mở rộng. Một graph chính xác của checkout, payments và database có ích hơn một biểu đồ đẹp bao quát toàn bộ cloud nhưng các cạnh chỉ suy từ tên.

## 15. Bài thực hành: inventory và dependency map cho orders-api

**Đề bài:** Trong một Alibaba Cloud account thử nghiệm hoặc bộ dữ liệu giả, xây inventory cho một hệ thống có VPC, vSwitch, Security Group, ACK/ECS, ALB, RDS và OSS. Thêm một service Java `orders-api` cùng một luồng nghiệp vụ "Đặt hàng". Nếu không có quyền truy cập cloud, sử dụng JSON mẫu, sơ đồ và giả lập dữ liệu, ghi rõ bước nào không thể xác minh trên nền tảng thật.

### 15.1. Chuẩn bị

1. Xác định phạm vi `environment=staging`, một account và một region; ghi thời điểm snapshot.
2. Lập danh sách thành phần: VPC, 2 vSwitch, Security Group, 1 ALB, ACK cluster và Deployment, RDS, OSS bucket, 1 service business và 1 team owner.
3. Định nghĩa 8–10 field bắt buộc trong node và 6–8 field trong edge: identity, relation type, nguồn, last seen, confidence, owner.
4. Đặt giả định về network và ứng dụng; phân biệt "quan sát trên cloud" với "khai báo bởi owner".

### 15.2. Thực hiện

**Bước A — Thu thập danh sách.** Mở Resource Center, tìm theo account/region/resource type và xuất kết quả; kiểm tra Cloud Config Global Resources nếu đã kích hoạt. Đánh dấu loại resource không hỗ trợ/không tìm được. Với dữ liệu giả, tạo một CSV/JSON chứa 10–20 node và source/timestamp.

**Bước B — Gắn owner và tag.** Đối chiếu `environment`, `application`, `owner_team`, `cost_center`; cố ý tạo hai resource thiếu tag owner và một resource có owner xung đột để kiểm tra quy trình triage.

**Bước C — Tạo edge hạ tầng.** Từ Resource Center/Cloud Config Related Resources hoặc API dịch vụ, nối vSwitch→VPC, workload→cluster và ALB→backend theo cấu hình được xác nhận. Ghi `source` và `confidence`.

**Bước D — Tạo edge ứng dụng.** Dùng ARMS Application Topology/traces hoặc tài liệu ứng dụng để nối `orders-api`→RDS/OSS/message queue; đánh dấu `declared` nếu chưa quan sát traffic.

**Bước E — Vẽ dependency map.** Dùng Mermaid hoặc công cụ graph do nhóm chọn. Phân biệt mũi tên "gọi/phụ thuộc" với "chạy trên/được sở hữu" bằng loại quan hệ; đảm bảo click/định danh node có thể tra inventory.

**Bước F — Đánh giá một thay đổi.** Giả định update Security Group của database hoặc thay RDS instance. Đi từ resource đích qua **reverse dependencies** đến `orders-api` và "Đặt hàng", ghi danh sách team cần thông báo, kiểm thử cần chạy và rollback plan.

**Bước G — Kiểm tra drift.** Cho thay đổi giả định một route/SG rule ngoài IaC; so Cloud Config timeline hoặc JSON snapshots trước/sau, ghi affected edges và sửa source of truth sau review.

**Bước H — Kiểm tra chất lượng.** Xóa một nguồn khỏi tập dữ liệu đầu vào mô phỏng lỗi quyền, chạy đồng bộ; xác minh pipeline báo `incomplete` và **không** tự đánh dấu resource còn sống là deleted.

**Bước I — Chi phí/vòng đời.** Thêm một EIP/disk "có vẻ không sử dụng"; phân tích dependency và owner trước khi đề xuất cleanup. Không xóa tài nguyên thật khi chưa có phê duyệt.

### 15.3. Ma trận kiểm thử

| Test | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | Hai resource cùng name ở hai account | Hai asset keys khác nhau |
| T02 | Resource đổi tên nhưng ID không đổi | Không tạo node mới |
| T03 | Resource bị replace và ID vật lý thay | Có node mới và edge lịch sử `REPLACED_BY` |
| T04 | Một vSwitch gắn VPC | Có edge hạ tầng đúng chiều và evidence |
| T05 | orders-api gọi RDS | Edge `DEPENDS_ON`, reverse traversal tới business service |
| T06 | ARMS không có traffic trong một giờ | Edge không bị xóa nếu chưa xác minh |
| T07 | Resource thiếu owner/cost center | Task cần gán owner, không tự đánh dấu unused |
| T08 | API scan thiếu một region do permission | Scan incomplete, không retire resource |
| T09 | RDS thay đổi | Impact list chứa orders-api và "Đặt hàng" |
| T10 | Resource ngoài scope Cloud Config | Có coverage gap, không tuyên bố không có drift |
| T11 | Thay Security Group | Có link ActionTrail/change ticket và smoke tests |
| T12 | Resource ứng viên cleanup | Owner approval và backup/retention check trước khi xóa |

### 15.4. Tiêu chí nghiệm thu

- Có ít nhất **10 resource/CI nodes** và **8 typed edges**, mỗi record có ID, account/region/scope, nguồn, thời gian quan sát.
- Không có node active trùng khóa; tên trùng giữa account vẫn phân biệt đúng.
- Có owner, service tier và business capability cho đường "Đặt hàng"; ghi rõ những trường thiếu và người chịu trách nhiệm.
- Có dependency map thể hiện hạ tầng, runtime và nghiệp vụ; hiểu chiều dependency và reverse impact.
- Thực hiện hai impact queries: đổi RDS và đổi Security Group; có điều kiện kiểm tra và rollback plan phù hợp.
- Có ít nhất một **coverage gap** và một **stale edge** được phát hiện, không gây xóa nhầm.
- Có báo cáo freshness, ownership coverage, số edge có evidence và tình trạng scan.
- Kế hoạch dọn tài nguyên có business owner approval, kiểm tra retention và ước tính chi phí.

## 16. Những sai lầm phổ biến

1. **Dùng tên resource làm ID duy nhất:** Cùng tên ở nhiều account/region gây ghi đè.
2. **Chỉ xuất danh sách một lần:** Sau vài đợt autoscaling/rollout, inventory không còn chính xác.
3. **Coi Resource Center là bản đồ nghiệp vụ đầy đủ:** Quan hệ ứng dụng/consumer chưa được xác nhận.
4. **Suy dependency từ tags hoặc cùng VPC:** Có thể tạo false edges và đánh giá sai tác động.
5. **Dùng Pod tạm làm CI chủ sở hữu dài hạn:** Pod được tạo và thay liên tục; cần ánh xạ về workload/service logic.
6. **Bỏ qua account/region không có quyền:** Dashboard báo "đủ tài nguyên" trong khi mất một phần phạm vi.
7. **Xóa node ngay lần đầu không tìm thấy:** API có thể timeout, thiếu quyền hoặc chưa đồng bộ.
8. **Không có source/timestamp cho edge:** Không biết ai xác nhận và thông tin còn đúng không.
9. **Xem trace không có nghĩa là không phụ thuộc:** Path không được instrument hoặc ít traffic có thể không xuất hiện.
10. **Đồng nhất `MANAGED_BY` và `DEPENDS_ON`:** IaC ownership không phải request path.
11. **Không phân biệt rủi ro read/write:** Một dependency write-critical khác với cache có fallback.
12. **Không mô hình dependency dùng chung:** Thay VPC, shared RDS, NAT hay central auth có thể tác động nhiều service.
13. **Coi Cloud Config có lịch sử trước khi kích hoạt:** Resource timeline có giới hạn phạm vi và thời gian.
14. **Tự động xóa "resource không có edge":** Có thể là backup, DR, batch hoặc chỉ thiếu nguồn quan sát.
15. **Đưa bí mật vào CMDB:** Mở rộng vùng rủi ro bảo mật không cần thiết.
16. **Chỉ kiểm tra kỹ thuật, quên business impact:** Không biết thay đổi ảnh hưởng khách hàng và owner nào.
17. **Không ghi lịch sử resource replaced/deleted:** Không điều tra được quan hệ trước/sau thay đổi.
18. **Không có quy trình owner review:** Dữ liệu liên tục mâu thuẫn giữa tags, IaC và người vận hành.

## 17. Tài liệu Alibaba Cloud để đối chiếu

Các trang dưới đây mô tả chức năng vào thời điểm biên soạn; kiểm tra edition, quyền, region và loại resource được hỗ trợ trong tài khoản đang dùng:

- [Resource Center — Overview](https://www.alibabacloud.com/help/en/resource-management/resource-center/product-overview/resource-center-overview): tìm kiếm tài nguyên xuyên sản phẩm/region/account, thông tin cơ bản.
- [Resource Center — Search resources](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/search-for-resources-3): xuất và lọc resource trong account.
- [Resource Center — Enable cross-account resource search](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/enable-cross-account-resource-search): quyền và service-linked role cho nhiều account.
- [Resource Center — View related resources](https://www.alibabacloud.com/help/en/resource-management/resource-center/user-guide/view-related-resources): hiển thị liên kết của các resource types được hỗ trợ.
- [Resource Directory — Overview](https://www.alibabacloud.com/help/en/resource-management/resource-directory/product-overview/resource-directory-overview): cấu trúc accounts/folders và quản trị tập trung.
- [Resource Management — Tag policies](https://www.alibabacloud.com/help/en/resource-management/tag/user-guide/overview): chuẩn hóa tags, cost allocation và quyền.
- [Cloud Config — Global resources](https://www.alibabacloud.com/help/en/cloud-config/latest/global-resources-overview): inventory cross-region trong phạm vi giám sát.
- [Cloud Config — View associated resources](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-resources-that-are-associated-with-a-resource): xem quan hệ và tài nguyên liên quan.
- [Cloud Config — View configuration change history](https://www.alibabacloud.com/help/en/cloud-config/latest/view-the-configuration-timeline-of-a-resource): thay đổi cấu hình và quan hệ, giới hạn chu kỳ kiểm tra.
- [Cloud Config — Configuration history sample](https://www.alibabacloud.com/help/en/cloud-config/latest/resource-snapshots-examples-of-resource-change-logs): cấu trúc relationship/relationshipDiff/configurationDiff.
- [ActionTrail — Overview](https://www.alibabacloud.com/help/en/actiontrail/product-overview/what-is-actiontrail): audit các thao tác quản trị, event history và trail.
- [ARMS — Application topology](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application-topology): gọi giữa services đã instrument, latency và errors.
- [ARMS — Application Monitoring](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/application/): application dependencies, DB, message queue, traces.
- [Resource Center — API overview](https://www.alibabacloud.com/help/en/resource-management/resource-center/developer-reference/api-resourcecenter-2022-12-01-overview): lựa chọn SDK/API cho tự động hóa discovery.

