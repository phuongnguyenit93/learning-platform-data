# Quản lý thời hạn, tài nguyên và chi phí của workspace

Workspace phát triển là môi trường làm việc được cấp cho một developer, một nhóm hoặc một nhiệm vụ cụ thể. Trong Internal Developer Platform (IDP), workspace có thể gồm compute, storage, network, database thử nghiệm, công cụ build, container runtime, IDE từ xa và các dịch vụ phụ trợ. Workspace giúp developer bắt đầu công việc nhanh mà không phải tự tạo từng tài nguyên, nhưng nếu không có vòng đời và giới hạn rõ ràng, chúng dễ trở thành tài nguyên bị bỏ quên, tiêu thụ capacity và tạo chi phí khó quy trách nhiệm.

Quản lý workspace cần cân bằng ba mục tiêu: developer có đủ tài nguyên để hoàn thành công việc; nền tảng phân bổ và thu hồi tài nguyên có thể dự đoán; tổ chức hiểu chi phí phát sinh và ai chịu trách nhiệm. Vì vậy, mỗi workspace cần có owner, mục đích, cấu hình tài nguyên, thời hạn, trạng thái hoạt động, ngân sách hoặc quota và chính sách gia hạn. IDP nên tự động hóa các bước tạo, theo dõi, cảnh báo, mở rộng, tạm dừng và cleanup, đồng thời cung cấp cách xem chi phí và yêu cầu ngoại lệ.

Bài viết trình bày cách phân loại workspace, xác định vòng đời, thiết kế TTL và gia hạn, phát hiện trạng thái idle, quản lý quota/capacity, ước tính và phân bổ chi phí, thu hồi tài nguyên an toàn và đo lường hiệu quả vận hành.

## Workspace là một đơn vị tài nguyên có owner và vòng đời

Workspace không chỉ là một namespace hay một máy ảo. Nó là tập hợp các tài nguyên và quyền được cấp để phục vụ một mục đích làm việc. Một workspace có thể tạo ra nhiều resource ở các hệ thống khác nhau; nếu chỉ theo dõi một thành phần chính, các tài nguyên phụ như volume, IP, snapshot, database hoặc secret lease có thể bị bỏ lại sau khi workspace kết thúc.

Một workspace record nên trả lời được:

- Ai sở hữu workspace và ai có quyền gia hạn?
- Workspace phục vụ project, repository, branch, ticket hoặc nhiệm vụ nào?
- Loại workspace và môi trường của nó là gì?
- Tài nguyên nào được cấp, giới hạn và đang sử dụng bao nhiêu?
- Workspace được tạo khi nào, hết hạn khi nào và có thể gia hạn theo điều kiện nào?
- Khi nào được xem là idle và tín hiệu nào được dùng để đánh giá?
- Chi phí được tính cho team, project hay cost center nào?
- Cleanup sẽ xóa, giữ hay lưu trữ từng loại tài nguyên ra sao?
- Có ngoại lệ nào đang hiệu lực và ai chịu trách nhiệm?

Nếu không có các thông tin này, nhóm platform khó phân biệt workspace còn được sử dụng với workspace đã bị bỏ quên, khó xử lý khi owner rời team và khó giải thích hóa đơn hạ tầng.

### Các loại workspace thường gặp

| Loại workspace | Mục đích | Đặc điểm vòng đời |
| --- | --- | --- |
| Personal development | Không gian làm việc riêng của developer | Có thể tồn tại lâu hơn preview workspace nhưng cần idle policy và owner |
| Team shared workspace | Môi trường dùng chung cho một nhóm hoặc một hệ thống | Owner là team; cần kiểm soát lịch sử thay đổi và lịch bảo trì |
| Pull request / preview workspace | Kiểm thử một thay đổi hoặc branch | Thường có TTL ngắn và được dọn khi PR đóng |
| Test workspace | Chạy test chức năng, tích hợp hoặc regression | Có thể được tạo theo test run và reset dữ liệu sau khi chạy |
| Training / workshop workspace | Học tập, demo hoặc workshop | Có thời điểm bắt đầu/kết thúc rõ và có thể xóa hàng loạt sau sự kiện |
| Sandbox / experiment workspace | Thử nghiệm công nghệ hoặc prototype | Cần quota, budget và hạn dùng; có thể yêu cầu gia hạn có lý do |
| Remote development workspace | IDE hoặc dev container chạy từ xa | Tài nguyên compute có thể tạm dừng khi idle, còn storage có thể giữ lại |

Không nên áp dụng một TTL giống nhau cho mọi loại workspace. Preview environment gắn với pull request thường có thời hạn ngắn; personal development workspace có thể cần giữ dữ liệu làm việc qua nhiều ngày. Shared workspace có thể không idle theo một người dùng cụ thể nhưng vẫn được sử dụng bởi cả team.

## Thiết kế metadata và ownership

IDP cần một record chuẩn để liên kết workspace với resource thực tế, owner, thời hạn và chi phí. Record này có thể được lưu trong platform database và đồng bộ vào service catalog hoặc hệ thống quản lý tài sản.

Các trường cơ bản:

| Trường | Ý nghĩa |
| --- | --- |
| `workspace_id` | Định danh ổn định của workspace |
| `workspace_type` | Personal, shared, preview, test, sandbox hoặc loại khác |
| `owner` / `owner_team` | Principal và team chịu trách nhiệm |
| `project_id` / `cost_center` | Đơn vị phân bổ chi phí |
| `purpose` | Mục đích tạo workspace |
| `source_ref` | Repository, branch, PR, ticket hoặc workshop liên quan |
| `environment` | Development, test, preview hoặc sandbox |
| `created_at` | Thời điểm tạo |
| `expires_at` | Thời điểm hết hạn hiện tại |
| `last_activity_at` | Thời điểm hoạt động có ý nghĩa gần nhất |
| `resource_profile` | Profile compute, storage, network và service phụ trợ |
| `resource_ids` | Danh sách hoặc tham chiếu tới tài nguyên được cấp |
| `quota_snapshot` | Giới hạn đã áp dụng khi tạo hoặc cập nhật |
| `cost_estimate` | Ước tính chi phí và thời điểm tính |
| `lifecycle_state` | Trạng thái vòng đời hiện tại |
| `retention_policy` | Quy tắc giữ dữ liệu và artifact khi cleanup |
| `exception_ref` | Tham chiếu ngoại lệ nếu được gia hạn hoặc vượt policy |

Ví dụ record minh họa:

```yaml
apiVersion: platform.example/v1
kind: DevelopmentWorkspace
metadata:
  id: ws-payments-7f31
  owner: user:developer-123
  ownerTeam: payments-platform
  project: payments
  costCenter: engineering-payments
spec:
  type: personal-development
  source:
    repository: payments/ledger-api
    branch: feature/ledger-export
  environment: development
  resourceProfile: dev-medium
  resources:
    cpu: "4"
    memory: 16Gi
    storage: 80Gi
  createdAt: "2026-12-01T09:00:00Z"
  expiresAt: "2026-12-15T09:00:00Z"
  idlePolicy: pause-compute-after-24h
  retentionPolicy: keep-home-volume-for-7d
  lifecycleState: ready
```

Schema trên chỉ minh họa. Tên trường và quy tắc phải theo API/metadata model của IDP. Không lưu secret hoặc credential trong workspace record. `last_activity_at` cần đến từ event có ý nghĩa, không nên cập nhật chỉ vì health check hoặc metric scrape để tránh workspace không bao giờ được xem là idle.

### Ai chịu trách nhiệm?

Ownership cần được phân biệt giữa tài nguyên nền tảng và nội dung do người dùng tạo:

| Hoạt động | Developer / application team | Platform team | Finance / FinOps |
| --- | --- | --- | --- |
| Chọn mục đích và profile workspace | R | C | I |
| Cung cấp API, scheduler và resource controller | I | A/R | I |
| Quản lý quota và capacity dùng chung | C | A/R | C |
| Cập nhật owner, project và cost center | A/R | C | C |
| Theo dõi chi phí và budget | R với chi phí của team | R với chi phí nền tảng | A/C theo mô hình tổ chức |
| Gia hạn workspace | R | C hoặc approve theo policy | C nếu vượt budget |
| Cleanup resource khi hết hạn | Xác nhận retention hoặc ngoại lệ | A/R về automation và đối soát | I |
| Xử lý tài nguyên bị orphan | Cung cấp thông tin nếu còn owner | A/R tìm owner và xử lý theo policy | C về phân bổ chi phí |

RACI cụ thể phụ thuộc tổ chức. Điều quan trọng là mỗi workspace có owner hợp lệ và mỗi loại resource có nhóm chịu trách nhiệm cleanup. Platform team không nên phải đoán ai sở hữu một volume hoặc database chỉ từ tên tài nguyên.

## Vòng đời workspace

Workspace cần một state machine rõ để việc cấp phát, gia hạn và cleanup có thể tự động hóa. Một mô hình đơn giản:

```mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Provisioning: policy pass
    Requested --> Rejected: policy deny
    Provisioning --> Ready: resources verified
    Provisioning --> Failed: provisioning error
    Ready --> Active: meaningful activity
    Active --> Idle: idle threshold reached
    Idle --> Active: activity resumes
    Idle --> ExpiryPending: warning window begins
    Ready --> ExpiryPending: expires soon
    Active --> ExpiryPending: expires soon
    ExpiryPending --> Extended: renewal approved
    Extended --> Active
    ExpiryPending --> Cleaning: expiry reached
    Cleaning --> Retained: required data retained
    Cleaning --> Deleted: cleanup verified
    Cleaning --> CleanupFailed: resource remains
    CleanupFailed --> Cleaning: reconciliation retry
    Retained --> Deleted: retention ends
    Failed --> Deleted: partial resources cleaned
    Rejected --> [*]
    Deleted --> [*]
```

Trạng thái cần phân biệt hoạt động của workspace với trạng thái tài nguyên. Ví dụ, workspace có thể ở `Idle` trong khi volume vẫn tồn tại và tiếp tục tính phí. Khi compute bị pause, workspace có thể vẫn ở trạng thái sẵn sàng khôi phục. Vì vậy, trạng thái tổng hợp nên được hỗ trợ bởi trạng thái của từng resource.

Các trạng thái gợi ý:

| Trạng thái | Ý nghĩa |
| --- | --- |
| `REQUESTED` | Đã nhận yêu cầu nhưng chưa cấp phát |
| `PROVISIONING` | Đang tạo tài nguyên |
| `READY` | Tài nguyên đã được kiểm tra và có thể sử dụng |
| `ACTIVE` | Có hoạt động có ý nghĩa trong khoảng thời gian gần đây |
| `IDLE` | Không có hoạt động theo tiêu chí của loại workspace |
| `EXPIRY_PENDING` | Sắp hết hạn và đang chờ owner phản hồi |
| `EXTENDED` | Đã được gia hạn theo policy |
| `PAUSED` | Compute hoặc một số thành phần đã tạm dừng; dữ liệu được giữ theo policy |
| `CLEANING` | Đang thu hồi tài nguyên |
| `RETAINED` | Một số dữ liệu hoặc artifact được giữ lại theo retention |
| `CLEANUP_FAILED` | Cleanup chưa hoàn tất và cần reconciliation |
| `DELETED` | Tài nguyên thuộc workspace đã được xử lý và đối soát |

Không dùng một trường boolean `active=true/false` để đại diện cho toàn bộ vòng đời. Một workspace có thể idle nhưng vẫn cần giữ storage; có thể expired nhưng cleanup chưa hoàn tất; hoặc deleted ở control plane nhưng còn tài nguyên ở provider. Trạng thái phải phản ánh điều kiện thực tế.

## Thiết kế TTL và chính sách gia hạn

Time to live (TTL) xác định thời hạn một workspace được phép tồn tại theo cấu hình hiện tại. TTL giúp giới hạn tài nguyên tạm và tạo điểm kiểm tra lại nhu cầu. Nó không nên được xem là thời điểm xóa mù quáng mọi dữ liệu.

### Chọn TTL theo loại workspace

Một chính sách minh họa:

| Loại workspace | TTL ban đầu gợi ý | Hành vi khi hết hạn |
| --- | --- | --- |
| PR preview | 1–3 ngày sau khi PR đóng hoặc không có hoạt động | Cleanup tự động sau cảnh báo ngắn |
| Test run | Theo thời gian test và thời gian giữ artifact | Xóa compute, giữ report theo retention |
| Workshop | Đến cuối sự kiện cộng khoảng đệm | Cleanup theo lịch sự kiện |
| Sandbox | 7–14 ngày | Yêu cầu owner gia hạn có mục đích và cost estimate |
| Personal development | 14–30 ngày không hoạt động, tùy profile | Pause compute trước; giữ storage trong thời hạn riêng |
| Team shared | Theo owner team và review định kỳ | Không chỉ dựa vào activity của một người; cần xác nhận team |

Các khoảng thời gian chỉ là ví dụ để thiết kế policy. Tổ chức cần điều chỉnh theo chi phí, thời gian phát triển, loại workload, dữ liệu và cam kết với developer.

TTL nên được tính từ một mốc rõ ràng: thời điểm tạo, thời điểm hoạt động gần nhất hoặc thời điểm PR đóng. Không nên âm thầm gia hạn TTL mỗi khi có bất kỳ request nào tới workspace; các health check, bot scan hoặc metric scrape có thể làm sai lệch tín hiệu.

### Tách idle timeout và absolute lifetime

- **Idle timeout:** thời gian không có hoạt động có ý nghĩa trước khi pause hoặc cảnh báo.
- **Absolute lifetime:** tuổi tối đa của workspace dù vẫn có hoạt động.
- **Retention period:** thời gian giữ storage, artifact hoặc backup sau khi compute đã dừng.
- **Renewal window:** khoảng thời gian owner có thể yêu cầu gia hạn trước khi cleanup.

Ví dụ, personal workspace có thể pause compute sau 24 giờ idle, giữ volume trong 14 ngày và có absolute lifetime 90 ngày trước khi cần review lại. Một PR preview có thể được cleanup sau khi PR đóng và qua grace period 6 giờ. Các mốc này cần được hiển thị rõ và có thể cấu hình theo policy.

### Gia hạn có điều kiện

Gia hạn nên yêu cầu:

- owner hoặc team hợp lệ;
- mục đích tiếp tục sử dụng;
- thời gian gia hạn đề xuất;
- resource profile và cost estimate hiện tại;
- quota/budget còn đủ;
- trạng thái dữ liệu và retention phù hợp;
- approval nếu vượt ngưỡng hoặc loại workspace yêu cầu.

Không nên gia hạn vô hạn chỉ bằng một thao tác lặp lại. Có thể giới hạn số lần gia hạn tự phục vụ hoặc yêu cầu review sau một absolute lifetime. Nếu workspace cần tồn tại lâu dài, hãy chuyển sang loại workspace persistent với owner, budget và support model rõ ràng.

## Phát hiện idle dựa trên hoạt động có ý nghĩa

Idle detection giúp tiết kiệm compute nhưng cần tránh tắt workspace đang được sử dụng. Một tín hiệu đơn lẻ như CPU thấp không đủ để kết luận workspace không còn giá trị. Developer có thể đang debug, đọc code, chờ test hoặc làm việc với dịch vụ chỉ thỉnh thoảng phát sinh tải.

### Kết hợp nhiều tín hiệu

Các tín hiệu có thể gồm:

| Tín hiệu | Ý nghĩa | Hạn chế |
| --- | --- | --- |
| IDE session | Có phiên IDE hoặc remote development đang kết nối | Phiên có thể mở nhưng không có người dùng thực |
| Terminal/SSH activity | Có thao tác shell gần đây | Background command có thể chạy lâu |
| CPU / memory | Mức sử dụng compute | Tải thấp không có nghĩa workspace không được dùng |
| Build/test job | Có pipeline hoặc test đang chạy | Cần phân biệt job treo và job dài hợp lệ |
| Git activity | Có commit, push hoặc pull request liên quan | Không phản ánh việc đọc, debug hoặc thiết kế |
| API / application event | Có request nghiệp vụ hoặc tác vụ đang chạy | Health check có thể tạo tín hiệu giả |
| Owner confirmation | Người dùng xác nhận còn cần workspace | Cần tránh tạo quá nhiều notification |
| Linked work item | PR, ticket hoặc task còn mở | Task mở không đảm bảo workspace đang cần compute |

Nên định nghĩa meaningful activity theo loại workspace. Với remote IDE, session tương tác và process được owner đánh dấu có thể quan trọng. Với PR preview, trạng thái PR và test run là tín hiệu mạnh. Với shared workspace, activity của bất kỳ thành viên được phép nào cũng có thể giữ workspace hoạt động.

### Tránh false positive và false negative

- **False idle:** workspace bị pause khi developer đang dùng hoặc job hợp lệ còn chạy.
- **False active:** workspace được giữ sống do health check, bot hoặc metric scrape dù không còn nhu cầu.

Để giảm lỗi:

- loại trừ health check và telemetry poll khỏi meaningful activity;
- tôn trọng job đang chạy và maintenance lock;
- dùng nhiều tín hiệu và ngưỡng riêng theo loại workspace;
- cảnh báo trước khi pause hoặc cleanup;
- cho phép owner đánh dấu một phiên làm việc dài có lý do;
- ghi nhận hoạt động gần nhất và lý do quyết định idle;
- kiểm tra trạng thái trước khi thực hiện hành động phá hủy.

Idle detection nên điều khiển các hành động theo cấp độ. Ví dụ, sau một khoảng idle, cảnh báo owner; tiếp theo pause compute; sau một thời gian giữ storage, yêu cầu gia hạn; chỉ sau khi hết TTL và grace period mới cleanup theo retention policy.

## Quản lý profile, quota và capacity

Resource profile giúp developer chọn cấu hình đã được kiểm thử thay vì phải tự chọn từng CPU, memory, disk và loại instance. Quota giới hạn mức sử dụng của project hoặc team; capacity planning bảo đảm nền tảng có đủ tài nguyên khi nhu cầu tăng.

### Thiết kế resource profile

Ví dụ profile:

| Profile | Compute | Storage | Mục đích |
| --- | --- | --- | --- |
| `dev-small` | 2 vCPU, 4 GiB RAM | 30 GiB | IDE, service nhỏ và unit test |
| `dev-medium` | 4 vCPU, 16 GiB RAM | 80 GiB | Phát triển ứng dụng thông thường |
| `dev-large` | 8 vCPU, 32 GiB RAM | 150 GiB | Build lớn hoặc integration test |
| `test-runner` | 4 vCPU, 8 GiB RAM | Ephemeral storage | Test run tự động |
| `gpu-experiment` | GPU profile được phê duyệt | Theo quota | Thử nghiệm workload cần accelerator |

Thông số chỉ mang tính minh họa. Profile thực tế cần gắn với loại máy, vùng, giới hạn network, chi phí, quota và mức hỗ trợ. Không nên cho phép developer chọn một profile đắt tiền mà không hiển thị chi phí và điều kiện sử dụng.

### Quota theo nhiều cấp

Quota có thể được áp dụng theo:

- cá nhân: số workspace hoặc tổng resource tối đa;
- project/team: tổng CPU, memory, storage và số resource;
- environment: giới hạn riêng cho dev, test, preview hoặc sandbox;
- loại resource: GPU, database, public IP, load balancer hoặc storage class;
- thời gian: giới hạn số giờ compute hoặc budget theo tháng;
- concurrency: số workspace hoặc provisioning job có thể chạy đồng thời.

Khi vượt quota, API cần trả lỗi có thể hành động: quota nào đã vượt, mức hiện tại, giới hạn, thời điểm reset hoặc cách xin ngoại lệ. Không nên chỉ trả `403` hoặc `resource unavailable` khiến developer không biết bước tiếp theo.

### Capacity planning

Platform team cần xem cả capacity đã cấp và capacity thực sự sử dụng. Một workspace có thể request 8 vCPU nhưng chỉ dùng trung bình 1 vCPU; ngược lại, nhiều workspace nhỏ có thể cùng tạo peak khi chạy build.

Theo dõi:

- requested, allocated và actual utilization;
- peak concurrency theo giờ/ngày;
- queue time khi tạo workspace;
- tỷ lệ provisioning thất bại do thiếu capacity;
- số workspace paused nhưng vẫn giữ storage;
- capacity dự phòng cho sự kiện hoặc release;
- headroom theo region, cluster và resource class.

Không nên overcommit mà không hiểu đặc tính workload. Với compute có thể co giãn, overcommit có thể hợp lý trong giới hạn; với memory, storage IOPS hoặc GPU, oversubscription có thể gây suy giảm khó dự đoán. Hãy đặt quota và admission policy theo từng loại tài nguyên.

## Ước tính và phân bổ chi phí workspace

Chi phí workspace không chỉ là compute. Nó có thể bao gồm storage, snapshot, network, database, license, observability, backup và phí dịch vụ quản lý. Nếu chỉ tính VM hoặc pod, dashboard sẽ đánh giá thấp chi phí thật.

### Thành phần chi phí

| Thành phần | Ví dụ cách tính |
| --- | --- |
| Compute | Đơn giá instance/vCPU/GPU × thời gian chạy |
| Memory | Có thể nằm trong giá compute hoặc tính theo profile |
| Storage | Dung lượng × thời gian, cộng IOPS/throughput nếu có |
| Snapshot/backup | Dung lượng lưu × retention period |
| Network | Data transfer, NAT, load balancer và IP |
| Managed service | Database, queue, cache theo capacity/request |
| License | IDE, build tool, security scanner hoặc SaaS seat |
| Observability | Log/metric/trace ingestion và retention |
| Platform overhead | Control plane, scheduler, API và support cost được phân bổ |

### Tính chi phí theo thời gian

Một mô hình đơn giản:

```text
Workspace cost
  = compute cost
  + storage cost
  + network cost
  + managed service cost
  + license cost
  + observability/backup cost
  + allocated platform overhead
```

Với compute tính theo giờ:

\[
C_{compute} = r_{hour} \times h_{running}
\]

Với storage tính theo GB-tháng:

\[
C_{storage} = r_{GB-month} \times GB \times \frac{days}{days_{billing-month}}
\]

Đây là công thức giản lược; bảng giá thực tế có thể gồm tier, minimum charge, IOPS, request, discount và region. Cần công bố currency, chu kỳ, nguồn giá và thời điểm cập nhật.

Ví dụ minh họa một workspace `dev-medium` chạy 6 giờ mỗi ngày trong 20 ngày làm việc:

| Thành phần | Giả định | Chi phí ước tính |
| --- | --- | ---: |
| Compute | 0,18 USD/giờ × 120 giờ | 21,60 USD |
| Storage | 80 GiB × 0,08 USD/GiB-tháng × 1 tháng | 6,40 USD |
| Snapshot | 40 GiB × 0,04 USD/GiB-tháng | 1,60 USD |
| Network | Estimate theo traffic | 2,00 USD |
| Observability | Estimate theo ingestion | 1,50 USD |
| **Tổng** | | **33,10 USD/tháng** |

Các số liệu chỉ nhằm minh họa cách phân rã. Workspace chạy liên tục 24/7 có chi phí compute khác; workspace pause compute nhưng giữ volume vẫn có storage cost. Dashboard cần thể hiện rõ phần nào giảm khi pause và phần nào tiếp tục phát sinh.

### Showback và chargeback

- **Showback:** hiển thị chi phí theo workspace, project hoặc team để owner hiểu mức tiêu thụ.
- **Chargeback:** phân bổ hoặc tính chi phí vào ngân sách/cost center của nhóm theo mô hình tài chính.

Nên bắt đầu với showback có dữ liệu đáng tin cậy trước khi áp dụng chargeback. Chi phí cần có tag hoặc metadata liên kết với `workspace_id`, `owner_team`, `project_id` và `cost_center`. Nếu resource không có tag hoặc được chia sẻ, cần có quy tắc phân bổ được công bố.

### Phân bổ chi phí dùng chung

Một số chi phí không thể gán trực tiếp cho một workspace, ví dụ control plane, shared runner, cluster overhead hoặc log platform. Có thể phân bổ theo:

- tỷ lệ CPU/memory request hoặc actual usage;
- số giờ workspace hoạt động;
- số build minute hoặc job;
- số developer active;
- mức resource profile hoặc tier;
- tỷ lệ sử dụng của project.

Không có một công thức hoàn hảo cho mọi chi phí. Chọn phương pháp dễ giải thích, ổn định và không tạo động lực sai. Ví dụ, nếu chia đều chi phí shared runner theo số developer, team có nhiều build workload có thể được trợ giá bởi team ít sử dụng. Có thể dùng mô hình kết hợp base fee và usage-based allocation.

## Tạm dừng, giữ dữ liệu và cleanup an toàn

Pause và cleanup là hai hành động khác nhau. Pause thường dừng compute nhưng giữ storage và metadata để developer quay lại. Cleanup thu hồi tài nguyên theo retention policy và có thể không khôi phục được dữ liệu.

### Phân loại resource theo hành vi vòng đời

| Resource | Khi pause | Khi cleanup |
| --- | --- | --- |
| Compute instance / dev pod | Stop hoặc scale về zero | Delete |
| Persistent volume | Giữ nguyên, tiếp tục tính phí | Snapshot/retain hoặc delete theo policy |
| Temporary database | Có thể stop nếu provider hỗ trợ | Export/retain nếu cần rồi delete |
| Public/private IP | Có thể giữ hoặc release theo cost/policy | Release nếu không còn dependency |
| Secret lease / certificate | Có thể revoke hoặc giữ theo thời hạn | Revoke và xóa reference |
| Network rule | Có thể giữ nếu workspace sẽ resume | Xóa sau khi xác nhận không còn consumer |
| Build artifact | Giữ theo retention | Xóa hoặc chuyển archive |
| Logs and test reports | Giữ theo retention | Xóa khi hết hạn và theo policy |

Cleanup cần theo dõi từng resource, không chỉ workspace parent. Nếu database bị xóa nhưng snapshot vẫn còn, chi phí có thể tiếp tục. Nếu volume bị xóa trước khi snapshot hoàn tất, dữ liệu có thể mất. Nếu network rule bị xóa trước khi workload dừng, quá trình cleanup có thể gây lỗi hoặc ảnh hưởng shared resource.

### Quy trình cleanup

1. Đánh dấu workspace `EXPIRY_PENDING` và thông báo owner.
2. Kiểm tra renewal request, exception và job đang chạy.
3. Xác minh resource thuộc workspace và không phải shared resource.
4. Thực hiện retention/snapshot/export nếu policy yêu cầu.
5. Thu hồi identity, secret lease và certificate.
6. Dừng workload và compute.
7. Xóa resource phụ thuộc theo thứ tự an toàn.
8. Đối soát provider để xác nhận resource đã được xóa hoặc giữ đúng policy.
9. Cập nhật catalog, cost allocation và trạng thái workspace.
10. Ghi audit, kết quả và các resource còn tồn tại cần xử lý.

Cleanup nên idempotent để có thể retry sau lỗi. Nếu một bước thất bại, workflow cần lưu checkpoint và tiếp tục từ trạng thái đã biết, thay vì chạy lại mọi thao tác một cách mù quáng.

### Grace period và bảo vệ dữ liệu

Trước khi xóa dữ liệu có thể khó tái tạo, cần có grace period hoặc xác nhận theo policy. Thông báo nên nêu rõ workspace nào hết hạn, tài nguyên nào sẽ dừng, dữ liệu nào sẽ giữ và khi nào xóa vĩnh viễn.

Không nên coi snapshot là backup hợp lệ nếu chưa kiểm tra khả năng restore và phạm vi dữ liệu. Với dữ liệu có retention/legal hold, cleanup phải tuân thủ yêu cầu lưu trữ. Với workspace chứa code chưa commit, cần cảnh báo developer đồng bộ thay đổi trước khi pause hoặc xóa volume.

## Thiết kế thông báo và trải nghiệm gia hạn

Thông báo là một phần của lifecycle, không phải việc gửi email tùy ý. Developer cần nhận thông tin đủ sớm để lưu công việc, gia hạn hoặc cho phép cleanup.

Một chuỗi thông báo có thể gồm:

| Thời điểm | Thông điệp | Hành động |
| --- | --- | --- |
| Khi tạo | Owner, profile, quota, cost estimate và expires_at | Xác nhận cấu hình và mục đích |
| Trước hạn | Workspace sẽ hết hạn trong khoảng thời gian đã định | Gia hạn, pause hoặc cleanup sớm |
| Khi idle | Workspace không có hoạt động có ý nghĩa | Resume activity hoặc pause compute |
| Trước cleanup | Nêu resource và dữ liệu sắp bị thu hồi | Gia hạn hoặc export dữ liệu theo policy |
| Sau cleanup | Kết quả, resource đã xóa và phần còn giữ | Xem audit hoặc yêu cầu hỗ trợ nếu cần |

Thông báo cần tới owner và team channel phù hợp. Nếu owner không còn tồn tại, hệ thống cần chuyển sang quy trình tìm owner hoặc reassignment, không gửi vô hạn tới một tài khoản đã bị vô hiệu hóa.

### Gia hạn từ portal hoặc CLI

Portal có thể hiển thị:

- thời điểm hết hạn hiện tại;
- thời gian idle và lần hoạt động gần nhất;
- resource profile và mức sử dụng;
- chi phí tháng hiện tại và dự kiến nếu gia hạn;
- quota/budget còn lại;
- lý do cần tiếp tục và thời gian gia hạn;
- điều kiện approval nếu vượt giới hạn.

CLI có thể cung cấp lệnh tương đương:

```bash
platform workspace describe ws-payments-7f31
platform workspace cost ws-payments-7f31
platform workspace renew ws-payments-7f31 --duration 7d --reason "Finish integration testing"
platform workspace pause ws-payments-7f31
```

Lệnh chỉ minh họa giao diện. API cần kiểm tra identity, owner, quota, budget và policy; không dựa vào việc client đã hiển thị form hay đã xác nhận.

## API và policy cho workspace lifecycle

Một platform API có thể cung cấp các operation:

| Endpoint minh họa | Mục đích |
| --- | --- |
| `POST /v1/workspaces` | Tạo workspace |
| `GET /v1/workspaces/{id}` | Xem metadata, owner và trạng thái |
| `GET /v1/workspaces/{id}/usage` | Xem mức sử dụng resource |
| `GET /v1/workspaces/{id}/cost` | Xem cost estimate và actual allocation |
| `POST /v1/workspaces/{id}/renewals` | Gửi yêu cầu gia hạn |
| `POST /v1/workspaces/{id}/pause` | Tạm dừng compute hoặc workspace theo policy |
| `POST /v1/workspaces/{id}/resume` | Khôi phục workspace |
| `POST /v1/workspaces/{id}/cleanup` | Yêu cầu cleanup theo policy |

Request tạo workspace có thể gồm:

```json
{
  "project": "payments",
  "type": "personal-development",
  "source": {
    "repository": "payments/ledger-api",
    "branch": "feature/ledger-export"
  },
  "resourceProfile": "dev-medium",
  "requestedTtl": "14d",
  "costCenter": "engineering-payments",
  "purpose": "Develop and test ledger export"
}
```

Policy engine có thể kiểm tra:

- owner có thuộc project và còn active không;
- profile có được phép trong environment không;
- TTL có nằm trong giới hạn của loại workspace không;
- quota/capacity/budget còn đủ không;
- resource có bắt buộc tag và cost center không;
- dataset, secret và network profile có phù hợp không;
- request có cần approval hoặc exception không.

Kết quả nên giải thích rõ quota hoặc policy nào chặn yêu cầu và cách khắc phục. Nếu API tạo workspace bất đồng bộ, trả job ID để người dùng theo dõi; không báo sẵn sàng trước khi tài nguyên được kiểm tra.

## Đo lường hiệu quả quản lý workspace

Chỉ số cần phản ánh chi phí, hiệu quả sử dụng và trải nghiệm developer. Giảm số workspace không phải mục tiêu độc lập nếu nó khiến developer mất môi trường cần thiết.

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Provisioning | Time to ready, provisioning success rate | Workspace có sẵn sàng nhanh và ổn định không? |
| Utilization | CPU/memory utilization, active hours, idle hours | Resource profile có phù hợp không? |
| Lifecycle | Workspace age, expiry compliance, renewal rate | Workspace có owner và thời hạn hợp lý không? |
| Cleanup | Cleanup success rate, orphaned resource count, cleanup duration | Tài nguyên có được thu hồi đầy đủ không? |
| Cost | Cost per workspace, cost per active developer, cost by profile/team | Chi phí có minh bạch và kiểm soát được không? |
| Quota/capacity | Quota denial, capacity headroom, queue time | Giới hạn có hợp lý và đủ capacity không? |
| Developer experience | Time to resume, lost-work incidents, renewal friction | Chính sách có làm gián đoạn công việc không? |
| Governance | Owner coverage, expired exception, untagged resource | Tài nguyên có owner và metadata đáng tin cậy không? |

Metric cần có định nghĩa, mẫu số, nguồn dữ liệu và phân nhóm theo loại workspace. `idle_hours` không nên tính khoảng thời gian compute đã pause như compute đang tiêu thụ; `cost_per_workspace` cần nói rõ có tính storage giữ lại và platform overhead không.

### Một số phép tính hữu ích

Tỷ lệ workspace idle:

\[
IdleRate = \frac{\text{Số workspace vượt idle threshold}}{\text{Tổng workspace đủ điều kiện}} \times 100\%
\]

Tỷ lệ cleanup thành công:

\[
CleanupSuccessRate = \frac{\text{Workspace đã đối soát sạch}}{\text{Workspace tới hạn cleanup}} \times 100\%
\]

Chi phí trung bình trên workspace active:

\[
CostPerActiveWorkspace = \frac{\text{Tổng chi phí workspace trong kỳ}}{\text{Số workspace active trong kỳ}}
\]

Các công thức cần quy định cách tính workspace active, xử lý workspace tồn tại một phần kỳ, shared resource và chi phí dùng chung. Nên báo cáo thêm median/p95 hoặc phân phối theo profile thay vì chỉ dùng trung bình.

## Ví dụ end-to-end: quản lý workspace phát triển ledger-api

Một developer thuộc team `payments-platform` yêu cầu workspace `dev-medium` cho nhánh `feature/ledger-export`.

1. **Request:** portal nhận project, repository, branch, profile, mục đích và TTL đề xuất 14 ngày.
2. **Authorization:** IDP xác minh developer thuộc team và có quyền tạo workspace trong project.
3. **Quota/cost:** policy kiểm tra quota CPU/memory/storage, capacity và budget; portal hiển thị cost estimate theo profile.
4. **Provision:** controller tạo remote IDE, compute, volume, network policy, workload identity và dependency test.
5. **Ownership:** workspace record lưu owner, team, cost center, resource IDs và expires_at.
6. **Activity:** IDE session và build/test event cập nhật meaningful activity; health check không tự gia hạn TTL.
7. **Idle:** sau 24 giờ không có hoạt động, hệ thống cảnh báo và pause compute theo policy; volume vẫn được giữ và hiển thị chi phí storage.
8. **Renewal:** developer gửi yêu cầu gia hạn 7 ngày kèm lý do; policy kiểm tra absolute lifetime, quota và budget.
9. **Expiry:** nếu không gia hạn, workspace vào `EXPIRY_PENDING`; owner được thông báo về dữ liệu sắp bị xóa.
10. **Cleanup:** controller thu hồi identity/secret, dừng compute, xử lý volume theo retention, xóa network rule và đối soát resource provider.
11. **Cost closeout:** cost allocation cập nhật kỳ sử dụng cuối cùng; dashboard ghi nhận chi phí compute, storage và cleanup.

Developer có thể resume workspace trong thời gian giữ volume, nhưng không thể dùng workspace đã hết retention hoặc đã cleanup. Nếu một resource không xóa được, trạng thái `CLEANUP_FAILED` giữ lại owner và chi phí để xử lý; không đánh dấu workspace đã deleted cho tới khi đối soát xong.

## Những lỗi thường gặp

| Lỗi | Hệ quả | Cách cải thiện |
| --- | --- | --- |
| Dùng chung TTL cho mọi workspace | Developer mất môi trường cần thiết hoặc tài nguyên tạm tồn tại quá lâu | TTL theo loại workspace và mục đích |
| Chỉ dùng CPU thấp để xác định idle | Pause nhầm workspace đang được dùng | Kết hợp IDE, job, owner và workload signals |
| Gia hạn vô hạn | Tài nguyên tạm trở thành tài nguyên không có review | Absolute lifetime và renewal có điều kiện |
| Pause bị coi như cleanup | Storage, IP và database vẫn phát sinh phí | Theo dõi lifecycle từng resource |
| Chỉ tính chi phí compute | Đánh giá thấp storage, network, backup và license | Cost breakdown đầy đủ |
| Không gắn owner/cost center | Chi phí không thể phân bổ và tài nguyên khó xử lý | Bắt buộc metadata hợp lệ khi tạo |
| Cleanup chỉ xóa namespace | Resource cloud và dữ liệu phụ thuộc bị bỏ lại | Resource inventory và reconciliation |
| Xóa volume ngay khi hết TTL | Mất code hoặc dữ liệu chưa đồng bộ | Grace period, cảnh báo và retention rõ |
| Chia sẻ quota không minh bạch | Team không biết vì sao bị từ chối hoặc hết capacity | Hiển thị quota, usage và cách xin ngoại lệ |
| Tối ưu cost bằng cách giảm resource quá mức | Build/test chậm và giảm trải nghiệm developer | Theo dõi cost cùng time-to-ready và productivity |
| Dùng activity của một cá nhân cho shared workspace | Pause workspace khi thành viên khác còn dùng | Activity aggregation theo owner team và workload |

## Checklist trước khi phát hành workspace self-service

Trước khi đưa một loại workspace vào IDP, nhóm platform nên xác nhận:

- loại workspace, mục đích và owner được định nghĩa;
- resource profile có giới hạn và cost estimate;
- workspace record lưu resource IDs, project, cost center và provenance;
- TTL, idle timeout, absolute lifetime và retention được phân biệt;
- renewal có lý do, quota/budget check và approval khi cần;
- idle detection dùng meaningful activity theo loại workspace;
- pause và cleanup có semantics khác nhau;
- cleanup bao phủ compute, storage, network, identity, secret, artifact và resource phụ thuộc;
- cleanup idempotent, có checkpoint và reconciliation khi lỗi;
- thông báo trước hạn và trước xóa dữ liệu rõ ràng;
- showback/chargeback có phương pháp phân bổ được công bố;
- dashboard theo dõi utilization, cost, owner coverage, expiry và orphaned resource;
- quy trình ngoại lệ và chuyển owner được hỗ trợ.

Quản lý workspace tốt giúp developer có môi trường đúng lúc và đúng cấu hình, đồng thời ngăn tài nguyên phát sinh chi phí vô hạn sau khi nhu cầu kết thúc. Khi IDP gắn owner, profile, quota, TTL, hoạt động và chi phí vào cùng một vòng đời, tổ chức có thể tự động hóa provisioning và cleanup mà vẫn giữ dữ liệu cần thiết, minh bạch trách nhiệm và bảo đảm trải nghiệm phát triển.
