# Giữ khả năng tích hợp nhiều nhà cung cấp mà không che mất giới hạn thực tế

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, Internal Developer Platform (IDP) giúp lập trình viên tự tạo dịch vụ, cấp tài nguyên và triển khai qua những lộ trình chuẩn. Nền tảng thường cần kết nối nhiều nhà cung cấp như cloud, Kubernetes, database, source control, CI/CD, registry và dịch vụ quan sát. Để người dùng có trải nghiệm nhất quán, IDP cần một mô hình tích hợp có thể tái sử dụng. Tuy nhiên, mỗi nhà cung cấp có API, khả năng, giới hạn, cách tính phí và ngữ nghĩa vận hành riêng.

Thiết kế tốt cần cân bằng hai mục tiêu: cung cấp một hợp đồng chung đủ ổn định để workflow không phụ thuộc vào từng API riêng lẻ, đồng thời công khai những khác biệt có ý nghĩa đối với quyết định của người dùng và người vận hành. Một abstraction quá mỏng buộc mọi workflow phải biết chi tiết của từng provider; một abstraction quá rộng có thể làm mất tính năng, che giấu giới hạn hoặc tạo cảm giác rằng mọi provider đều thay thế cho nhau.

## 1. Vì sao IDP cần tích hợp nhiều nhà cung cấp?

Một dịch vụ nội bộ có thể dùng source control của tổ chức, chạy trên Kubernetes, lưu dữ liệu trong managed database, build qua CI/CD và gửi telemetry tới nền tảng quan sát. Một team khác có thể dùng cloud hoặc runtime khác nhưng vẫn cần cùng quy trình self-service: yêu cầu tài nguyên, kiểm tra policy, theo dõi provisioning và nhận kết quả.

Tích hợp nhiều provider đem lại một số lợi ích:

- **Linh hoạt về hạ tầng:** lựa chọn provider theo vùng, yêu cầu dữ liệu, năng lực kỹ thuật hoặc thỏa thuận tổ chức.
- **Giảm phụ thuộc vào một hệ thống:** có thể chuyển một số workload khi điều kiện kinh doanh hoặc kỹ thuật thay đổi.
- **Tái sử dụng workflow:** các bước nghiệp vụ như yêu cầu database hoặc đăng ký service có thể dùng chung.
- **Chuẩn hóa trải nghiệm:** lập trình viên dùng cùng một API hoặc portal dù tài nguyên được tạo ở hệ thống đích khác nhau.
- **Quản trị tập trung:** identity, policy, quota, audit và catalog có thể được áp dụng theo mô hình chung.

Những lợi ích này không đồng nghĩa mọi workload có thể di chuyển tự do giữa các provider. Database có thể khác về engine version, extension, backup semantics, replication, encryption, network integration và cách khôi phục. Một dịch vụ Kubernetes có thể phụ thuộc vào load balancer, storage class hoặc identity mechanism riêng của cluster. Nền tảng cần thể hiện những khác biệt đó trước khi người dùng chọn provider.

## 2. Phân lớp tích hợp và ranh giới abstraction

Một kiến trúc phổ biến gồm API self-service, bộ điều phối và adapter/provider integration. API nhận yêu cầu theo khái niệm mà người dùng hiểu. Workflow quyết định thứ tự công việc và kiểm tra điều kiện. Adapter chuyển yêu cầu chuẩn thành thao tác cụ thể trên hệ thống đích.

```mermaid
flowchart TB
    DEV["Lập trình viên / Portal / CLI"] --> API["Self-service API"]
    API --> POLICY["Identity · Policy · Quota"]
    API --> ORCH["Workflow / Resource Controller"]
    ORCH --> CONTRACT["Resource contract chung"]
    CONTRACT --> SELECT["Provider selection và capability check"]
    SELECT --> ADAPTER_A["Adapter Provider A"]
    SELECT --> ADAPTER_B["Adapter Provider B"]
    SELECT --> ADAPTER_C["Adapter Provider C"]
    ADAPTER_A --> A["Cloud / Database / Cluster A"]
    ADAPTER_B --> B["Cloud / Database / Cluster B"]
    ADAPTER_C --> C["Private platform / Service C"]
    A --> RESULT["Normalized result + provider details"]
    B --> RESULT
    C --> RESULT
    RESULT --> STATE["Desired / Effective / Observed state"]
    STATE --> CATALOG["Service catalog và audit"]
    STATE --> API
```

Các lớp có thể nằm trong một ứng dụng modular hoặc nhiều dịch vụ riêng. Ranh giới quan trọng là hợp đồng giữa workflow và adapter: workflow yêu cầu một ý định tài nguyên có cấu trúc; adapter chịu trách nhiệm chuyển ý định đó thành thao tác tương ứng và trả kết quả có thể diễn giải.

### Abstraction nên đặt ở mức ý định

Ví dụ, workflow có thể yêu cầu:

> Đảm bảo một database PostgreSQL cho service `orders-api` trong môi trường staging, có backup policy phù hợp và endpoint chỉ truy cập qua network nội bộ.

Workflow không cần chứa trực tiếp lệnh riêng của từng cloud. Adapter chịu trách nhiệm chọn API, cấu hình instance, network, backup và secret reference theo provider đã chọn.

Hợp đồng chung nên mô tả những khái niệm có ý nghĩa ổn định như:

- Loại tài nguyên và mục đích sử dụng.
- Owner, môi trường và vùng dữ liệu.
- Profile hiệu năng hoặc dung lượng.
- Yêu cầu bảo mật và khả năng quan sát.
- Chính sách backup, retention và khả năng phục hồi.
- Tham chiếu tới network, identity và secret.
- Điều kiện sẵn sàng và cách theo dõi trạng thái.

Không nên cố đưa mọi tham số của mọi provider vào một object khổng lồ. Các trường chung nên biểu diễn ý nghĩa nghiệp vụ; những tính năng riêng cần được công bố qua capability hoặc extension có namespace rõ ràng.

## 3. Resource contract chung và phần mở rộng theo provider

Một resource contract là hợp đồng dữ liệu mà API, workflow và adapter cùng hiểu. Contract cần có schema, semantics và quy tắc versioning. Chỉ có tên trường giống nhau là chưa đủ; các bên phải hiểu cùng ý nghĩa và đơn vị.

Ví dụ contract yêu cầu database:

```yaml
apiVersion: platform.example/v1
kind: DatabaseRequest
metadata:
  name: orders-staging-db
  owner: team-commerce
  service: orders-api
spec:
  engine:
    family: postgresql
    version: "16"
  placement:
    environment: staging
    region: region-a
    dataClassification: internal
  capacity:
    profile: standard
    storageGiB: 100
  availability:
    backup:
      enabled: true
      retentionDays: 7
    highAvailability: false
  network:
    exposure: private
  provider:
    selection: automatic
```

Đây là ví dụ minh họa. Trong một triển khai thực tế, schema cần xác định đơn vị, giá trị hợp lệ, default, giới hạn và ý nghĩa từng trường. Ví dụ `highAvailability: true` phải định nghĩa rõ yêu cầu về failover, topology hoặc SLA nào; không thể giả định mọi provider triển khai nó theo cùng một cách.

### Phần mở rộng cho khả năng riêng

Khi một provider cung cấp tính năng hữu ích không có ở nơi khác, có thể biểu diễn phần mở rộng tách biệt:

```yaml
spec:
  provider:
    selection: provider-a
    extensions:
      provider-a.example/maintenanceWindow: "sun-02:00-04:00"
      provider-a.example/performanceInsights: true
```

Extension cần khai báo provider nào hỗ trợ, schema, tác động và hành vi khi provider không được chọn. Không nên đặt tham số riêng vào trường chung nếu ý nghĩa của nó không tương đương ở các provider khác. Khi người dùng yêu cầu extension, hệ thống phải xác thực provider đã chọn có capability đó.

### Chuẩn hóa đầu ra nhưng giữ chi tiết gốc

Adapter nên trả kết quả chuẩn hóa cho các workflow phổ biến, ví dụ:

- `resourceId` nội bộ và `providerResourceId`.
- `provisioningStatus` và `readinessConditions`.
- `endpointRef` hoặc secret reference.
- `region`, `provider`, `resourceProfile`.
- `createdAt`, `lastObservedAt` và lỗi có cấu trúc.

Đồng thời, cần giữ provider reference và thông tin chẩn đoán phù hợp để operator điều tra. Không nên biến mọi lỗi provider thành một thông báo chung như `PROVISION_FAILED`, vì mã lỗi gốc và context có thể cần thiết khi xử lý rate limit, quota hoặc sự cố vùng.

## 4. Capability discovery: biết provider thực sự hỗ trợ gì

Không nên giả định provider hỗ trợ một tính năng chỉ vì nó có thể tạo được loại tài nguyên tương ứng. Capability cần được mô tả và kiểm tra trước khi chấp nhận yêu cầu.

Một capability có thể mô tả:

- Loại resource và engine/runtime được hỗ trợ.
- Phiên bản hoặc profile khả dụng.
- Region, zone và network mode.
- Backup, restore, replication và high availability.
- Encryption, identity integration và private connectivity.
- Quota, giới hạn kích thước và concurrency.
- Các extension riêng và điều kiện sử dụng.
- Trạng thái capability: được hỗ trợ, thử nghiệm, hạn chế hoặc không hỗ trợ.

Ví dụ ma trận capability cho managed PostgreSQL:

| Khả năng | Provider A | Provider B | Private platform |
|---|---|---|---|
| PostgreSQL 16 | Có | Có | Có, theo cụm được chọn |
| Private endpoint | Có | Có, giới hạn region | Có |
| Backup tự động | Có | Có | Phụ thuộc profile vận hành |
| Point-in-time recovery | Có | Chỉ một số cấu hình | Chưa xác nhận |
| Read replica | Có | Có | Có, cần cấu hình riêng |
| Customer-managed key | Có | Không ở region đã chọn | Có qua hệ thống key nội bộ |
| Multi-zone HA | Có | Có, giới hạn profile | Chỉ một số cụm |

Các giá trị trong bảng chỉ minh họa cách biểu diễn; capability thực tế phải được lấy từ tài liệu, cấu hình và kiểm thử của từng provider. “Chưa xác nhận” cần được xem là chưa thể cam kết, không phải tự động tương đương với “có”.

### Capability theo điều kiện, không chỉ theo tên provider

Một tính năng có thể được hỗ trợ ở region này nhưng không có ở region khác, hoặc chỉ khả dụng với một engine version và profile nhất định. Do đó, capability query nên nhận context như:

- Provider và account/project.
- Region hoặc cluster.
- Loại resource, engine và version.
- Môi trường và phân loại dữ liệu.
- Profile hoặc tier được yêu cầu.
- Policy và quota áp dụng cho team.

Kết quả cần chỉ ra capability nào đáp ứng, capability nào không đáp ứng và lý do. Việc chọn provider tự động chỉ nên diễn ra sau khi lọc theo những điều kiện bắt buộc.

## 5. Chọn provider và xử lý khả năng không tương đương

Provider selection có thể do người dùng chỉ định, do policy quyết định hoặc do scheduler chọn dựa trên tiêu chí. Dù cách nào, hệ thống cần minh bạch về cơ sở lựa chọn.

### Tiêu chí lựa chọn

Các yếu tố thường cần xét:

- Capability bắt buộc và khả năng tương thích.
- Vùng dữ liệu, residency và network connectivity.
- Security control và identity integration.
- Availability, latency và yêu cầu phục hồi.
- Quota và capacity hiện có.
- Chi phí dự kiến và mô hình billing.
- Vận hành, hỗ trợ, kỹ năng nội bộ và mức độ trưởng thành.
- Khả năng di chuyển dữ liệu và rủi ro lock-in.

Không nên chọn provider chỉ dựa trên giá thấp nhất nếu provider đó không đáp ứng backup, encryption hoặc residency bắt buộc. Policy cần lọc các lựa chọn không hợp lệ trước; sau đó có thể xếp hạng những lựa chọn còn lại theo chi phí, hiệu năng hoặc mục tiêu khác.

### Không hỗ trợ một capability bắt buộc

Nếu người dùng yêu cầu point-in-time recovery nhưng provider đã chọn không hỗ trợ ở region đó, IDP cần phản hồi rõ. Có thể:

1. Từ chối yêu cầu và giải thích capability không đáp ứng.
2. Đề xuất provider hoặc region khác nếu policy cho phép.
3. Đề xuất một profile khác có capability tương đương đã được xác minh.
4. Yêu cầu người dùng thay đổi yêu cầu hoặc xin exception theo quy trình.

Không được âm thầm bỏ qua thuộc tính bắt buộc và báo tài nguyên đã được tạo thành công. Nếu một yêu cầu được giảm mức đáp ứng, người dùng phải biết rõ khác biệt và xác nhận theo chính sách.

### Tương đương ngữ nghĩa quan trọng hơn tên trường

Hai provider có thể cùng có trường `backupRetentionDays`, nhưng cách tính retention, thời điểm snapshot, phạm vi transaction consistency và thời gian lưu có thể khác nhau. Tương tự, `highAvailability` có thể biểu thị failover đồng bộ ở một provider nhưng chỉ là standby bất đồng bộ ở provider khác.

Trước khi đưa một thuộc tính vào contract chung, nhóm nền tảng cần xác định:

- Ý nghĩa nghiệp vụ mà người dùng mong đợi.
- Hành vi tối thiểu để xem là đáp ứng.
- Cách kiểm chứng trên từng provider.
- Các sai khác được chấp nhận và phải công bố.
- Trường hợp không thể ánh xạ an toàn.

Nếu không thể định nghĩa ngữ nghĩa chung, hãy giữ thuộc tính đó dưới dạng capability hoặc extension riêng thay vì tạo một abstraction giả.

## 6. Adapter: cô lập khác biệt nhưng không làm mất thông tin

Adapter chuyển resource contract thành API, IaC module, controller hoặc lệnh của provider. Nó cũng chuyển trạng thái, output và lỗi từ provider về mô hình mà IDP hiểu.

Một adapter nên chịu trách nhiệm:

1. Xác thực capability và điều kiện đầu vào trước provisioning.
2. Ánh xạ field chung sang tham số provider.
3. Thêm cấu hình provider-specific theo extension đã khai báo.
4. Thực hiện thao tác bằng identity có quyền tối thiểu.
5. Theo dõi operation bất đồng bộ và truy vấn trạng thái thực tế.
6. Chuẩn hóa kết quả, condition và lỗi mà không làm mất mã gốc cần thiết.
7. Hỗ trợ idempotency, retry an toàn và reconciliation.
8. Công bố version adapter và các capability đã kiểm chứng.

### Adapter không nên chứa policy nghiệp vụ toàn cục

Policy như “team nào được tạo database production” hoặc “dữ liệu phân loại restricted phải ở region nào” nên được đánh giá ở lớp policy của IDP. Adapter vẫn cần kiểm tra điều kiện kỹ thuật và quyền ở provider, nhưng không nên trở thành nơi duy nhất chứa quy tắc tổ chức. Tách biệt này giúp policy nhất quán giữa các provider.

### Chọn cơ chế triển khai phù hợp

Adapter có thể gọi API provider trực tiếp, dùng Terraform/OpenTofu hoặc công cụ IaC khác, hoặc giao việc cho controller/operator. Mỗi cách có trade-off:

| Cách tích hợp | Phù hợp khi | Điểm cần quản lý |
|---|---|---|
| Provider API trực tiếp | Cần phản hồi chi tiết, operation API rõ và adapter có thể quản lý state | Retry, idempotency, schema drift và API version |
| IaC tool | Muốn quản lý desired state, plan, state và thay đổi hạ tầng theo cấu hình có phiên bản | State backend, locking, provider plugin, plan review và drift |
| Controller / Operator | Cần reconcile liên tục giữa desired và observed state | Reconcile loop, rate limit, status conditions và ownership |
| Pipeline job | Quy trình provisioning đã chuẩn hóa qua pipeline nội bộ | Theo dõi job, credential, artifact và xử lý timeout |

Không cần buộc mọi provider dùng cùng một cơ chế triển khai. Điều quan trọng là adapter giữ được hợp đồng chung và báo cáo chính xác kết quả, giới hạn cùng trạng thái.

## 7. Desired state, effective state và observed state trong môi trường đa provider

Khi có nhiều provider, cần phân biệt rõ ba trạng thái:

- **Desired state:** ý định tài nguyên mà người dùng khai báo.
- **Effective state:** cấu hình đã được chuẩn hóa, kiểm tra policy, quota và capability của provider.
- **Observed state:** tình trạng thực tế được đọc từ hệ thống đích.

Ví dụ, người dùng yêu cầu database có 100 GB storage và backup 14 ngày. Provider B chỉ hỗ trợ retention 7 hoặc 30 ngày trong region đã chọn. Effective state không thể âm thầm đổi thành 7 ngày. Hệ thống cần từ chối, đề xuất 30 ngày hoặc yêu cầu xác nhận nếu chính sách cho phép. Sau provisioning, observed state cần xác nhận dung lượng và retention thực tế.

### Provider drift và reconcile

Controller cần so sánh các field do IDP quản lý với trạng thái thực tế. Tuy nhiên, provider có thể tự sinh ID, endpoint, IP hoặc metadata. Adapter phải xác định field nào được quản lý, field nào chỉ quan sát và field nào do provider kiểm soát.

Nếu observed state lệch effective state, hệ thống cần phân loại:

- Drift có thể tự sửa an toàn.
- Drift cần approval hoặc operator review.
- Sai lệch do provider cập nhật hoặc field có semantics khác.
- Trạng thái chưa xác định do dữ liệu quan sát cũ hoặc provider API không khả dụng.

Không nên liên tục áp dụng lại một cấu hình không được provider hỗ trợ. Adapter cần trả capability hoặc lỗi rõ ràng để workflow dừng và yêu cầu quyết định phù hợp.

## 8. Bảo mật và phân quyền xuyên suốt tích hợp

Mỗi provider có cơ chế identity và permission riêng. IDP cần ánh xạ danh tính tổ chức sang workload identity hoặc service account có phạm vi quyền tối thiểu trên hệ thống đích.

Các nguyên tắc quan trọng:

- Dùng credential ngắn hạn hoặc workload identity khi provider hỗ trợ.
- Tách identity của từng môi trường, account hoặc loại workflow khi cần.
- Giới hạn quyền theo resource scope và action; tránh credential quản trị toàn cục.
- Lưu secret trong secret manager và chỉ truyền reference qua workflow.
- Ghi audit cả principal khởi tạo lẫn workload identity thực thi.
- Xoay vòng credential và thu hồi quyền khi adapter hoặc integration không còn được sử dụng.
- Bảo vệ provider-specific output và log vì chúng có thể chứa endpoint hoặc metadata nhạy cảm.

Policy của IDP cần được đánh giá trước khi gọi provider; provider IAM vẫn là lớp bảo vệ bổ sung. Không nên coi policy ở portal là đủ hoặc giả định credential của adapter sẽ tự giới hạn theo người yêu cầu nếu không có cơ chế delegation rõ ràng.

## 9. Chi phí, quota và giới hạn vận hành

Chi phí của cùng một profile có thể khác đáng kể giữa provider, region và mô hình billing. Ngoài compute hoặc database, còn có thể phát sinh storage, backup, I/O, network egress, snapshot, IP, logging và phí quản lý.

Trước khi chọn provider, IDP nên:

- Tính ước lượng từ cấu hình và khu vực cụ thể.
- Công bố các thành phần đã tính và chưa tính.
- Kiểm tra quota và capacity theo account, region hoặc cluster.
- Gắn owner, cost center và tag để phân bổ chi phí.
- Hiển thị các giới hạn như kích thước tối đa, số replica, rate limit và thời gian provisioning dự kiến.
- Theo dõi chi phí thực tế sau khi tài nguyên hoạt động.

Quota và capacity không đồng nghĩa. Một account có thể còn quota theo giới hạn cấu hình nhưng region không còn capacity tức thời; ngược lại, provider còn capacity nhưng team đã hết quota theo policy. Hai điều kiện cần được kiểm tra và báo lỗi riêng.

## 10. Ví dụ: yêu cầu database qua hai provider

Giả sử team Commerce cần PostgreSQL cho `orders-api` ở staging. IDP nhận một request theo contract chung, sau đó lọc provider theo region, private connectivity, backup retention và quota.

```yaml
request:
  service: orders-api
  owner: team-commerce
  environment: staging
  database:
    engine: postgresql
    version: "16"
    profile: standard
    storageGiB: 100
    backupRetentionDays: 14
    networkExposure: private
  providerPreference: automatic
```

Giả sử capability registry trả về:

| Điều kiện | Provider A | Provider B |
|---|---|---|
| PostgreSQL 16 trong region yêu cầu | Đáp ứng | Đáp ứng |
| Private connectivity | Đáp ứng | Đáp ứng |
| Backup retention 14 ngày | Đáp ứng | Chỉ hỗ trợ 7 hoặc 30 ngày |
| Quota team còn đủ | Đáp ứng | Đáp ứng |
| Chi phí ước tính | 150 USD/tháng | 132 USD/tháng nếu dùng 7 ngày; 145 USD/tháng nếu dùng 30 ngày |

Các con số và capability trên chỉ là dữ liệu giả định để minh họa. Nếu backup retention 14 ngày là yêu cầu bắt buộc, Provider B không đủ điều kiện dù chi phí có thể thấp hơn. Nếu policy và người dùng cho phép 30 ngày, Provider B có thể trở thành lựa chọn hợp lệ; preview cần cho biết thay đổi này và chi phí tương ứng trước khi xác nhận.

Sau khi chọn provider, adapter tạo database và trả provider resource ID, endpoint reference, trạng thái provisioning cùng các điều kiện readiness. IDP lưu provider mapping trong resource state và catalog. Workflow chỉ báo thành công khi observed state xác nhận cấu hình đáp ứng effective state, không chỉ khi provider chấp nhận lệnh tạo.

## 11. Giữ khả năng di chuyển thực tế

Khả năng tích hợp nhiều provider không tự động tạo ra portability. Để giảm chi phí chuyển đổi, cần xác định phần nào có thể mang đi và phần nào gắn với provider.

Các thực hành hỗ trợ portability:

- Giữ cấu hình ứng dụng, template và deployment manifest ở định dạng có thể quản lý phiên bản.
- Tách business workflow khỏi API provider-specific.
- Dùng container image và artifact có thể truy cập từ các môi trường mục tiêu nếu phù hợp.
- Chuẩn hóa contract và metadata, nhưng giữ provider reference để vận hành.
- Kiểm thử backup/restore và data export, không chỉ kiểm thử tạo tài nguyên.
- Ghi nhận dependency vào dịch vụ độc quyền như queue, IAM hoặc database extension.
- Xác định kế hoạch chuyển dữ liệu, DNS, network, secret và cutover.
- Đánh giá chi phí thoát (egress, export, migration) và thời gian chuyển đổi.

Không nên tuyên bố một resource “portable” chỉ vì nó có cùng tên loại trong contract. Portability cần được đánh giá theo dữ liệu, API semantics, dependency, hiệu năng, bảo mật và khả năng phục hồi. Với một số dịch vụ managed, lựa chọn hợp lý có thể là chấp nhận lock-in có chủ đích vì lợi ích vận hành lớn hơn chi phí chuyển đổi dự kiến.

## 12. Versioning và vòng đời adapter

API provider và capability thay đổi theo thời gian. Adapter cần có version, owner, tài liệu tương thích và quy trình phát hành. Nên theo dõi:

- API version và provider plugin version.
- Resource contract version mà adapter hỗ trợ.
- Capability đã được kiểm thử theo region/profile.
- Các field deprecated hoặc thay đổi semantics.
- Lỗi tương thích và migration cần thiết.
- Trạng thái vận hành, support window và thời điểm ngừng hỗ trợ.

Khi adapter thay đổi mapping của một field, cần đánh giá ảnh hưởng tới tài nguyên hiện có và workflow đang chạy. Không nên âm thầm đổi effective state hoặc hành vi reconcile của resource đã được tạo. Có thể phát hành adapter version mới và dùng migration có kiểm soát.

## 13. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
|---|---|---|
| Coi mọi provider có cùng capability | Workflow báo thành công dù một yêu cầu bắt buộc không được đáp ứng | Capability discovery theo region, profile và version |
| Chuẩn hóa mọi tham số provider vào một schema chung | Contract phình to và mất ngữ nghĩa | Chỉ chuẩn hóa khái niệm thực sự chung; dùng extension có namespace |
| Che giấu khác biệt về backup hoặc HA | Người dùng hiểu sai mức bảo vệ dữ liệu | Định nghĩa semantics và postcondition có thể kiểm chứng |
| Chọn provider chỉ theo giá | Bỏ qua residency, quota, network hoặc reliability | Lọc điều kiện bắt buộc trước khi xếp hạng chi phí |
| Bỏ qua provider-specific error | Khó điều tra và retry sai loại lỗi | Chuẩn hóa category nhưng giữ code và context gốc |
| Để workflow gọi API từng provider trực tiếp | Logic tích hợp bị phân tán và khó thay đổi | Đặt adapter với contract rõ ràng |
| Dùng credential quản trị chung | Phạm vi ảnh hưởng lớn khi credential bị lộ | Workload identity và least privilege |
| Giả định multi-provider đồng nghĩa portability | Đánh giá thấp data migration và dependency | Kiểm thử export/restore, cutover và chi phí thoát |
| Không version hóa adapter và capability | Thay đổi provider có thể phá workflow cũ | Versioning, compatibility test và migration plan |

## 14. Câu hỏi kiểm tra thiết kế

1. Resource contract chung mô tả ý định nào và những tham số nào cần để provider-specific?
2. Làm thế nào để biết một provider hỗ trợ capability trong đúng region, profile và engine version?
3. Nếu một capability bắt buộc không được hỗ trợ, IDP từ chối, đề xuất lựa chọn khác hay yêu cầu xác nhận theo quy tắc nào?
4. Những thuộc tính nào có ngữ nghĩa đủ tương đương để đưa vào contract chung?
5. Adapter chuẩn hóa kết quả và lỗi ra sao mà vẫn giữ thông tin cần cho điều tra?
6. Policy toàn cục được tách khỏi provider-specific permission như thế nào?
7. Quota, capacity và cost được kiểm tra và hiển thị riêng ra sao?
8. Làm thế nào để giữ desired, effective và observed state nhất quán khi provider có giới hạn khác nhau?
9. Khả năng portability của resource đã được kiểm chứng bằng data export, restore và dependency mapping chưa?
10. Khi adapter hoặc provider API thay đổi, workflow và tài nguyên đang tồn tại được bảo vệ ra sao?

Tích hợp nhiều nhà cung cấp hiệu quả cần một hợp đồng chung có giới hạn rõ, capability discovery theo ngữ cảnh và adapter giữ được cả kết quả chuẩn hóa lẫn chi tiết riêng. Khi IDP công khai khác biệt về tính năng, chi phí, quota và semantics, lập trình viên có thể lựa chọn có hiểu biết, còn nhóm nền tảng vẫn tái sử dụng workflow mà không hứa hẹn khả năng di chuyển vượt quá thực tế.
