# Quản lý thời hạn, tài nguyên và chi phí của workspace

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **workspace, phiên làm việc, tài nguyên compute, storage, dependency sandbox và chi phí**; xác định đối tượng nào có vòng đời độc lập.
2. Thiết kế vòng đời workspace từ yêu cầu, cấp phát, hoạt động, idle, suspend, resume, rebuild đến delete; chọn TTL và quy tắc gia hạn theo mục đích sử dụng.
3. Ước lượng và quản lý **CPU, RAM, disk, network, GPU, cache và dịch vụ phụ trợ** theo profile, workload và mức độ ưu tiên.
4. Áp dụng **quota, fair scheduling, capacity planning, autosuspend và cleanup** để bảo đảm nhiều nhóm cùng dùng nền tảng mà không gây lãng phí hoặc làm giảm trải nghiệm.
5. Thiết kế cơ chế **cost allocation, showback, chargeback, budget alerts và unit economics** để xác định chi phí theo team, project, workspace và tác vụ.
6. Kết nối chính sách tài nguyên/chi phí với **service catalog, development profile, self-service API, guardrail và hoạt động vận hành** của Internal Developer Platform (IDP).
7. Xây runbook xử lý workspace idle, thiếu capacity, storage tăng bất thường, resource mồ côi và hóa đơn vượt dự báo; chọn KPI cân bằng Developer Experience và FinOps.

## 1. Vì sao workspace cần được quản lý như một dịch vụ có vòng đời?

Một nhóm 80 developer sử dụng remote workspace để phát triển frontend, API, worker và monorepo. Mỗi người tạo vài workspace cho các branch khác nhau. Sau vài tuần, một số workspace vẫn chạy dù developer đã chuyển sang dự án khác; volume chứa source và cache tiếp tục tăng; database sandbox còn tồn tại sau khi Pod bị xóa; nhóm build nặng chiếm phần lớn node capacity vào đầu giờ làm việc. Hóa đơn compute tăng nhưng không ai biết workspace nào tạo ra chi phí.

Những vấn đề thường gặp:

- Workspace được tạo nhanh nhưng không có **owner, thời hạn hoặc chính sách kết thúc**.
- Một profile nhỏ được dùng cho monorepo lớn, gây build chậm; người dùng tự tăng tài nguyên hoặc tạo nhiều workspace để né giới hạn.
- Autosuspend dựa trên CPU thấp khiến workspace đang chạy test dài bị dừng.
- Suspend giải phóng compute nhưng không giải phóng storage, snapshot hoặc dịch vụ phụ trợ.
- Một volume tăng lên hàng trăm GB vì dependency cache và build artifacts không được giới hạn.
- Team có nhiều workspace active nhưng ít giờ làm việc thực tế; budget chỉ thấy tổng hóa đơn mà không thấy nguyên nhân.
- Quota cứng quá thấp làm developer không thể chạy hai project song song; quota quá cao làm một nhóm chiếm capacity của nhóm khác.
- Chi phí remote workspace giảm nhưng thời gian resume và chờ scheduler tăng, khiến developer mất thời gian.

Vì vậy, workspace cần được quản lý như **một dịch vụ nền tảng có chủ sở hữu, mức dịch vụ, tài nguyên, vòng đời và đơn vị chi phí**. Quản lý chi phí không chỉ là tắt máy; phải bảo đảm developer có môi trường đủ nhanh, đủ ổn định và có thể dự đoán.

Chủ đề thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun định hướng xây Internal Developer Platform như **sản phẩm nội bộ** giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua golden path; kết hợp service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và đo trải nghiệm developer. Workspace là một trong những sản phẩm con của nền tảng, nên chính sách tài nguyên/chi phí cần xuất hiện ngay trong hành trình tự phục vụ.

> **Nguyên tắc:** cấp đúng tài nguyên cho tác vụ, giữ tài nguyên trong thời gian cần thiết, ghi nhận chi phí về đúng owner và đo cả hiệu quả lẫn trải nghiệm.

## 2. Phân biệt workspace với các tài nguyên liên quan

Một workspace không phải một tài nguyên đơn lẻ. Nó thường là một **nhóm tài nguyên liên kết** có vòng đời khác nhau.

| Đối tượng | Ví dụ | Có thể dừng/xóa độc lập? | Chi phí thường gặp |
|---|---|---|---|
| **Workspace record** | ID, owner, profile, repo, state | Bản ghi điều khiển có thể archive sau cleanup | Thường không đáng kể |
| **Compute instance** | VM, Pod, container, node reservation | Có | CPU/RAM/GPU/host capacity |
| **Persistent volume** | Home/source volume, PVC, disk | Có, nhưng cần kiểm tra retention | GB-tháng, IOPS, snapshot |
| **Ephemeral storage** | Container writable layer, tmp, local SSD | Thường mất khi dừng/xóa | Disk/host capacity |
| **Dependency sandbox** | Database, Redis, queue, bucket | Có thể có lease riêng | Compute, storage, requests, egress |
| **Network resource** | Load balancer, IP, NAT, tunnel, gateway | Có | Giờ hoạt động, request, data transfer |
| **Image/cache** | Workspace image, package/build cache | Có thể quản lý tập trung | Registry storage, bandwidth, cache nodes |
| **Credential/lease** | Token, DB role, cloud session | Phải revoke/expire riêng | Thường gián tiếp; có chi phí vận hành |
| **Observability data** | Logs, metrics, traces | Có retention riêng | Ingestion, indexing, retention |
| **Preview environment** | App deployment cho PR | Không đồng nhất với IDE workspace | Compute, network, dependencies |

### 2.1. Workspace, session và resource lease

- **Workspace** là môi trường phát triển có định danh, owner, profile, repository/ref và chính sách.
- **Session** là khoảng thời gian developer kết nối và tương tác với workspace; một workspace có thể có nhiều session theo thời gian.
- **Compute lease** là khoảng thời gian tài nguyên compute được giữ hoặc chạy.
- **Storage lease/retention** là quy tắc giữ volume và dữ liệu.
- **Dependency lease** là thời hạn của database, queue hoặc sandbox được cấp cho workspace.
- **Credential lease** là thời hạn credential được phép sử dụng.

Các lease này không nhất thiết kết thúc cùng lúc. Ví dụ autosuspend có thể dừng compute nhưng giữ volume trong 7 ngày; DB sandbox có thể hết hạn sau 24 giờ; token có thể hết hạn sau 15 phút. IDP phải hiển thị và điều phối các vòng đời riêng.

### 2.2. Đừng nhầm workspace với preview environment

Workspace là nơi developer viết code, chạy terminal, build và debug. Preview environment là nơi ứng dụng được triển khai để review hoặc kiểm thử. Một pull request có thể có:

- Một workspace của tác giả.
- Một preview environment cho reviewer.
- Một database sandbox dùng riêng cho integration tests.
- CI jobs tạm thời chạy test.

Các đối tượng có thể liên kết cùng PR nhưng có compute, storage, identity, TTL, cost owner và cleanup khác nhau. Nút **Delete workspace** không nên xóa preview hoặc database ngoài phạm vi đã công bố.

### 2.3. Resource owner và cost owner

**Resource owner** chịu trách nhiệm về mục đích và vòng đời tài nguyên. **Cost owner** là team/project/budget nhận phần chi phí. Hai bên có thể khác nhau: platform team vận hành cluster nhưng chi phí workspace được phân bổ cho nhóm sản phẩm. Mỗi resource cần có mapping rõ tới cả hai.

## 3. Vòng đời workspace và các thời điểm quyết định

Một workspace nên có state machine có thể quan sát và thao tác idempotent.

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Policy/quota không đạt
    Validating --> Provisioning: Đủ điều kiện
    Provisioning --> Bootstrapping
    Bootstrapping --> Ready: Smoke checks đạt
    Bootstrapping --> Failed: Image/network/setup lỗi
    Failed --> Provisioning: Retry có kiểm soát
    Ready --> Active: Developer kết nối
    Active --> Idle: Không còn hoạt động theo policy
    Idle --> Suspended: Autosuspend hoặc yêu cầu
    Suspended --> Resuming: Developer mở lại
    Resuming --> Ready: Restore và checks đạt
    Ready --> Rebuilding: Nâng profile/image
    Rebuilding --> Ready: Validation đạt
    Ready --> Expiring: Gần hết TTL
    Suspended --> Expiring: Sắp hết retention
    Expiring --> Ready: Gia hạn được duyệt
    Expiring --> Deleting: Hết hạn
    Ready --> Deleting: User yêu cầu xóa
    Suspended --> Deleting: User yêu cầu xóa
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
    Rejected --> [*]
~~~

Đây là **mô hình trạng thái tham khảo**, không phải enum mặc định của Kubernetes hoặc một nhà cung cấp workspace. Hệ thống có thể bổ sung `WAITING_FOR_CAPACITY`, `DEGRADED`, `DELETE_FAILED`, `MANUAL_REVIEW` và `RETAINED_BY_POLICY`.

### 3.1. Điều kiện của các trạng thái

| Trạng thái | Ý nghĩa vận hành | Chi phí có thể còn |
|---|---|---|
| **REQUESTED** | Đã nhận yêu cầu, chưa cấp tài nguyên | Rất nhỏ |
| **VALIDATING** | Kiểm tra quyền, quota, profile, region và budget | Control-plane overhead |
| **PROVISIONING** | Cấp VM/Pod, volume, network, identity | Compute có thể bắt đầu phát sinh |
| **BOOTSTRAPPING** | Clone source, cài dependencies, chạy doctor | Compute, network, registry |
| **READY** | Có thể kết nối và hoàn thành checks đã định nghĩa | Compute, storage, network |
| **ACTIVE** | Có session hoặc hoạt động được tính là đang dùng | Compute và phụ thuộc |
| **IDLE** | Không có hoạt động theo định nghĩa idle | Compute vẫn có thể chạy |
| **SUSPENDED** | Compute đã dừng/giải phóng theo contract | Storage, snapshot, resource giữ lại |
| **RESUMING** | Khôi phục compute, mount volume, refresh credential | Compute và storage/network |
| **EXPIRING** | Đang tới hạn, cần gia hạn hoặc cleanup | Tùy tài nguyên |
| **DELETING** | Thu hồi và dọn tài nguyên | Có thể còn phí tới khi provider xác nhận |
| **DELETED** | Cleanup đã được xác minh, retention ngoại lệ được ghi rõ | Chỉ dữ liệu được giữ hợp lệ |

Không báo `DELETED` khi chỉ xóa Pod hoặc workspace record. Phải kiểm tra các tài nguyên phụ thuộc như PVC, disk snapshot, IP, load balancer, database, queue, bucket, network rule và credential lease theo chính sách.

### 3.2. Sự kiện cần ghi

Mỗi lần chuyển trạng thái nên có:

- Workspace ID, owner principal, team và cost center.
- Profile/version, repository/ref hoặc commit theo phạm vi được phép ghi.
- Resource IDs/provider IDs được tạo hoặc thu hồi.
- Operation ID, thời điểm bắt đầu/kết thúc và kết quả từng bước.
- Lý do suspend/delete/resize/expire.
- Quota/budget/policy revision áp dụng.
- Cost allocation metadata và region.
- Error code cùng hành động retry/remediation.

Không cần lưu source code, raw secret hoặc terminal history để quản lý vòng đời. Event metadata phải được bảo vệ theo quyền truy cập và retention.

## 4. Chính sách thời hạn: idle timeout, TTL và retention

Ba khái niệm thường bị dùng lẫn:

- **Idle timeout:** thời gian không hoạt động trước khi suspend.
- **Maximum lifetime / TTL:** thời gian tồn tại tối đa của workspace hoặc lease trước khi cần gia hạn/xóa.
- **Data retention:** thời gian giữ volume, snapshot, logs hoặc dữ liệu sau khi compute dừng/xóa.

Một workspace có thể suspend sau 30 phút idle, có maximum lifetime 14 ngày và giữ volume tối đa 7 ngày sau khi hết hạn. Đây chỉ là ví dụ; chính sách phải dựa trên workload, bảo mật, dữ liệu và cost model.

### 4.1. Định nghĩa idle dựa trên công việc, không chỉ CPU

CPU thấp không đồng nghĩa developer không cần workspace. Họ có thể đang:

- Đọc code hoặc tài liệu.
- Chờ một test suite dài hoặc debugger pause.
- Tham gia pairing nhưng ít gõ phím.
- Chờ phản hồi từ CI hoặc dịch vụ phụ trợ.
- Đang kết nối qua IDE nhưng app process không dùng CPU.

Ngược lại, CPU cao có thể là process bị treo hoặc vòng lặp vô hạn, không phải developer đang làm việc hiệu quả.

Một idle policy có thể kết hợp:

1. Session IDE/gateway còn hoạt động hay không.
2. Terminal/interactive process được đánh dấu là task dài hạn.
3. Build/test job đang chạy và có deadline.
4. Resource activity với ngưỡng và cửa sổ quan sát.
5. Workspace có trạng thái user-declared như `keep-awake` trong giới hạn policy.
6. Thời gian kể từ thao tác tương tác gần nhất, nếu được thu thập phù hợp quyền riêng tư.

**Không nên giám sát phím bấm hoặc nội dung terminal để xác định năng suất.** Chỉ cần metadata tối thiểu để quyết định idle theo chính sách được công bố.

### 4.2. Các ví dụ chính sách theo loại workspace

| Loại | Idle suspend tham khảo | Maximum lifetime tham khảo | Retention sau delete |
|---|---:|---:|---|
| **Ephemeral PR workspace** | 15–30 phút | 1–3 ngày | Xóa nhanh sau khi PR đóng, trừ retention cần thiết |
| **Developer daily workspace** | 30–60 phút | 7–14 ngày, có gia hạn | Giữ source volume theo chính sách team |
| **Long-running build/debug** | Theo job/task marker | Có deadline và owner | Lưu artifact/log cần thiết |
| **Workshop/training** | 10–20 phút | Theo lịch sự kiện | Dọn sau thời hạn thông báo |
| **Restricted-data workspace** | Theo security policy | Ngắn và có approval nếu cần | Retention theo data policy |
| **GPU/large compute** | Ngắn hơn nếu không có task active | Theo budget/approval | Cache/dataset có vòng đời riêng |

Các khoảng thời gian là **ví dụ để xây policy**, không phải ngưỡng bắt buộc. Đặc biệt workspace chứa dữ liệu bị hạn chế có thể phải có quy tắc retention/xóa khác hẳn workspace dùng synthetic fixtures.

### 4.3. Cảnh báo trước khi hết hạn

Một UX tốt thông báo:

- Thời điểm suspend dự kiến.
- Thời điểm workspace/volume hết hạn.
- Dữ liệu nào sẽ giữ, dữ liệu nào sẽ xóa.
- Cách gia hạn hợp lệ và giới hạn tối đa.
- Cách push/backup source chưa commit theo contract.
- Người/nhóm hỗ trợ nếu cần giữ tài nguyên lâu hơn.

Không dùng một cảnh báo chung “workspace sắp bị xóa” nếu thực tế chỉ suspend compute. Phải phân biệt **stop compute, giữ storage, xóa workspace và deprovision dependencies**.

### 4.4. Gia hạn cần có điều kiện

Gia hạn có thể kiểm tra:

- Owner còn active và thuộc team được phép.
- Workspace vẫn gắn project/repo đang được hỗ trợ.
- Budget/quota còn phù hợp.
- Data classification và region không thay đổi.
- Resource có hoạt động hoặc lý do được công bố.
- Exception có approver, scope và expiry.

Không để nút **Extend** tạo quyền giữ tài nguyên vô hạn. Có thể giới hạn số lần gia hạn, thời gian tổng và yêu cầu approval với workspace lớn hoặc chi phí cao.
# Quản lý thời hạn, tài nguyên và chi phí của workspace

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt workspace, session, compute, storage, dependency sandbox và chi phí; xác định đối tượng có vòng đời độc lập.
2. Thiết kế vòng đời workspace từ yêu cầu, cấp phát, hoạt động, idle, suspend, resume, rebuild đến delete; chọn TTL và quy tắc gia hạn.
3. Ước lượng CPU, RAM, disk, network, GPU, cache và dịch vụ phụ trợ theo profile và workload.
4. Áp dụng quota, fair scheduling, capacity planning, autosuspend và cleanup cho nhiều nhóm dùng chung nền tảng.
5. Thiết kế cost allocation, showback, chargeback, budget alerts và unit economics theo team, project, workspace và tác vụ.
6. Kết nối chính sách tài nguyên/chi phí với service catalog, development profile, self-service API và guardrail của Internal Developer Platform (IDP).
7. Xây runbook cho workspace idle, thiếu capacity, storage tăng, resource mồ côi và ngân sách vượt dự báo; chọn KPI cân bằng Developer Experience và FinOps.

## 1. Vì sao workspace cần được quản lý như một dịch vụ có vòng đời?

Một nhóm 80 developer dùng remote workspace cho frontend, API, worker và monorepo. Mỗi người tạo vài workspace theo branch. Sau vài tuần, workspace vẫn chạy dù developer đã chuyển dự án; volume và cache tăng; database sandbox còn tồn tại sau khi Pod bị xóa; nhóm build nặng chiếm node capacity vào đầu giờ làm việc. Hóa đơn tăng nhưng không ai biết workspace nào tạo chi phí.

Vấn đề thường gặp:

- Workspace không có owner, thời hạn hoặc chính sách kết thúc.
- Profile nhỏ được dùng cho monorepo lớn, gây build chậm; người dùng tự tăng tài nguyên hoặc tạo nhiều workspace để né giới hạn.
- Autosuspend dựa trên CPU thấp khiến workspace đang chạy test dài bị dừng.
- Suspend giải phóng compute nhưng không giải phóng storage, snapshot hoặc dịch vụ phụ trợ.
- Volume tăng do dependency cache và build artifacts không được giới hạn.
- Team có nhiều workspace active nhưng ít giờ làm việc thực tế; budget chỉ thấy tổng hóa đơn.
- Quota quá thấp làm developer không thể chạy hai project song song; quota quá cao làm một nhóm chiếm capacity của nhóm khác.
- Chi phí giảm nhưng thời gian resume và chờ scheduler tăng, khiến developer mất thời gian.

Workspace cần được quản lý như **một dịch vụ nền tảng có owner, mức dịch vụ, tài nguyên, vòng đời và đơn vị chi phí**. Quản lý chi phí không chỉ là tắt máy; phải bảo đảm developer có môi trường đủ nhanh, ổn định và dự đoán được.

Chủ đề thuộc chương **Môi trường lập trình** của mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**. Mô-đun định hướng xây Internal Developer Platform như **sản phẩm nội bộ** giúp lập trình viên tự tạo service, cấp tài nguyên và triển khai qua golden path; kết hợp service catalog, template, self-service API, chính sách bảo vệ, vận hành nền tảng và đo trải nghiệm developer. Workspace là một sản phẩm con của nền tảng, nên chính sách tài nguyên/chi phí cần xuất hiện ngay trong hành trình tự phục vụ.

> **Nguyên tắc:** cấp đúng tài nguyên cho tác vụ, giữ tài nguyên trong thời gian cần thiết, ghi nhận chi phí về đúng owner và đo cả hiệu quả lẫn trải nghiệm.

## 2. Phân biệt workspace với các tài nguyên liên quan

Một workspace không phải một tài nguyên đơn lẻ. Nó thường là một **nhóm tài nguyên liên kết** có vòng đời khác nhau.

| Đối tượng | Ví dụ | Có thể dừng/xóa độc lập? | Chi phí thường gặp |
|---|---|---|---|
| Workspace record | ID, owner, profile, repo, state | Có thể archive sau cleanup | Thường không đáng kể |
| Compute instance | VM, Pod, container, node reservation | Có | CPU/RAM/GPU/host capacity |
| Persistent volume | Home/source volume, PVC, disk | Có, cần kiểm tra retention | GB-tháng, IOPS, snapshot |
| Ephemeral storage | Writable layer, tmp, local SSD | Thường mất khi dừng/xóa | Disk/host capacity |
| Dependency sandbox | Database, Redis, queue, bucket | Có lease riêng | Compute, storage, requests, egress |
| Network resource | Load balancer, IP, NAT, tunnel, gateway | Có | Giờ hoạt động, request, data transfer |
| Image/cache | Workspace image, package/build cache | Quản lý tập trung | Registry storage, bandwidth |
| Credential/lease | Token, DB role, cloud session | Phải revoke/expire riêng | Chi phí vận hành gián tiếp |
| Observability data | Logs, metrics, traces | Có retention riêng | Ingestion, indexing, retention |
| Preview environment | App deployment cho PR | Khác IDE workspace | Compute, network, dependencies |

### 2.1. Workspace, session và resource lease

- **Workspace:** môi trường phát triển có định danh, owner, profile, repository/ref và chính sách.
- **Session:** khoảng thời gian developer kết nối và tương tác; một workspace có thể có nhiều session.
- **Compute lease:** khoảng thời gian tài nguyên compute được giữ hoặc chạy.
- **Storage lease/retention:** quy tắc giữ volume và dữ liệu.
- **Dependency lease:** thời hạn database, queue hoặc sandbox được cấp.
- **Credential lease:** thời hạn credential được phép sử dụng.

Các lease không nhất thiết kết thúc cùng lúc. Autosuspend có thể dừng compute nhưng giữ volume 7 ngày; DB sandbox hết hạn sau 24 giờ; token hết hạn sau 15 phút. IDP phải hiển thị và điều phối các vòng đời riêng.

### 2.2. Workspace khác preview environment

Workspace là nơi developer viết code, chạy terminal, build và debug. Preview environment là nơi ứng dụng được triển khai để review hoặc kiểm thử. Một pull request có thể có workspace của tác giả, preview cho reviewer, database sandbox và CI jobs riêng. Các đối tượng liên kết cùng PR nhưng có compute, storage, identity, TTL, cost owner và cleanup khác nhau. Nút **Delete workspace** không nên xóa preview hoặc database ngoài phạm vi đã công bố.

### 2.3. Resource owner và cost owner

**Resource owner** chịu trách nhiệm về mục đích và vòng đời tài nguyên. **Cost owner** là team/project/budget nhận chi phí. Platform team có thể vận hành cluster trong khi chi phí workspace được phân bổ cho nhóm sản phẩm. Mỗi resource cần mapping rõ tới cả hai.

## 3. Vòng đời workspace và các thời điểm quyết định

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Validating
    Validating --> Rejected: Policy/quota không đạt
    Validating --> Provisioning: Đủ điều kiện
    Provisioning --> Bootstrapping
    Bootstrapping --> Ready: Smoke checks đạt
    Bootstrapping --> Failed: Image/network/setup lỗi
    Failed --> Provisioning: Retry có kiểm soát
    Ready --> Active: Developer kết nối
    Active --> Idle: Không còn hoạt động theo policy
    Idle --> Suspended: Autosuspend hoặc yêu cầu
    Suspended --> Resuming: Developer mở lại
    Resuming --> Ready: Restore và checks đạt
    Ready --> Rebuilding: Nâng profile/image
    Rebuilding --> Ready: Validation đạt
    Ready --> Expiring: Gần hết TTL
    Suspended --> Expiring: Sắp hết retention
    Expiring --> Ready: Gia hạn được duyệt
    Expiring --> Deleting: Hết hạn
    Ready --> Deleting: User yêu cầu xóa
    Suspended --> Deleting: User yêu cầu xóa
    Deleting --> Deleted: Cleanup verified
    Deleted --> [*]
    Rejected --> [*]
~~~

Đây là **mô hình trạng thái tham khảo**, không phải enum mặc định của Kubernetes hoặc nhà cung cấp workspace. Hệ thống có thể bổ sung §WAITING_FOR_CAPACITY§, §DEGRADED§, §DELETE_FAILED§, §MANUAL_REVIEW§ và §RETAINED_BY_POLICY§.

### 3.1. Điều kiện của các trạng thái

| Trạng thái | Ý nghĩa vận hành | Chi phí có thể còn |
|---|---|---|
| REQUESTED | Đã nhận yêu cầu, chưa cấp tài nguyên | Rất nhỏ |
| VALIDATING | Kiểm tra quyền, quota, profile, region và budget | Control-plane overhead |
| PROVISIONING | Cấp VM/Pod, volume, network, identity | Compute có thể bắt đầu phát sinh |
| BOOTSTRAPPING | Clone source, cài dependencies, chạy doctor | Compute, network, registry |
| READY | Có thể kết nối và hoàn thành checks đã định nghĩa | Compute, storage, network |
| ACTIVE | Có session hoặc hoạt động được tính là đang dùng | Compute và phụ thuộc |
| IDLE | Không có hoạt động theo định nghĩa idle | Compute vẫn có thể chạy |
| SUSPENDED | Compute đã dừng/giải phóng theo contract | Storage, snapshot, resource giữ lại |
| RESUMING | Khôi phục compute, mount volume, refresh credential | Compute và storage/network |
| EXPIRING | Đang tới hạn, cần gia hạn hoặc cleanup | Tùy tài nguyên |
| DELETING | Thu hồi và dọn tài nguyên | Có thể còn phí tới khi provider xác nhận |
| DELETED | Cleanup đã xác minh, retention ngoại lệ được ghi rõ | Chỉ dữ liệu được giữ hợp lệ |

Không báo §DELETED§ khi chỉ xóa Pod hoặc workspace record. Phải kiểm tra PVC, disk snapshot, IP, load balancer, database, queue, bucket, network rule và credential lease theo chính sách.

### 3.2. Sự kiện cần ghi

Mỗi lần chuyển trạng thái nên có workspace ID, owner principal, team và cost center; profile/version; resource IDs/provider IDs; operation ID; thời điểm và kết quả; lý do suspend/delete/resize/expire; quota/budget/policy revision; cost allocation metadata; error code và remediation. Không cần lưu source code, raw secret hoặc terminal history để quản lý vòng đời. Event metadata phải được bảo vệ theo quyền và retention.

## 4. Chính sách thời hạn: idle timeout, TTL và retention

Ba khái niệm thường bị dùng lẫn:

- **Idle timeout:** thời gian không hoạt động trước khi suspend.
- **Maximum lifetime / TTL:** thời gian tồn tại tối đa của workspace hoặc lease trước khi cần gia hạn/xóa.
- **Data retention:** thời gian giữ volume, snapshot, logs hoặc dữ liệu sau khi compute dừng/xóa.

Một workspace có thể suspend sau 30 phút idle, có maximum lifetime 14 ngày và giữ volume tối đa 7 ngày sau khi hết hạn. Đây chỉ là ví dụ; chính sách phải dựa trên workload, bảo mật, dữ liệu và cost model.

### 4.1. Định nghĩa idle dựa trên công việc, không chỉ CPU

CPU thấp không đồng nghĩa developer không cần workspace. Họ có thể đang đọc code/tài liệu, chờ test dài hoặc debugger, pairing, chờ CI hay sử dụng IDE với process ít CPU. CPU cao có thể là process bị treo hoặc vòng lặp vô hạn.

Một idle policy có thể kết hợp:

1. Session IDE/gateway còn hoạt động hay không.
2. Terminal/interactive process được đánh dấu là task dài hạn.
3. Build/test job đang chạy và có deadline.
4. Resource activity với ngưỡng và cửa sổ quan sát.
5. Workspace có trạng thái user-declared như §keep-awake§ trong giới hạn policy.
6. Thời gian kể từ thao tác tương tác gần nhất, nếu thu thập phù hợp quyền riêng tư.

**Không nên giám sát phím bấm hoặc nội dung terminal để xác định năng suất.** Chỉ cần metadata tối thiểu để quyết định idle theo chính sách được công bố.

### 4.2. Ví dụ chính sách theo loại workspace

| Loại | Idle suspend tham khảo | Maximum lifetime tham khảo | Retention sau delete |
|---|---:|---:|---|
| Ephemeral PR workspace | 15–30 phút | 1–3 ngày | Xóa sau khi PR đóng, trừ retention cần thiết |
| Developer daily workspace | 30–60 phút | 7–14 ngày, có gia hạn | Giữ source volume theo chính sách team |
| Long-running build/debug | Theo job/task marker | Có deadline và owner | Lưu artifact/log cần thiết |
| Workshop/training | 10–20 phút | Theo lịch sự kiện | Dọn sau thời hạn thông báo |
| Restricted-data workspace | Theo security policy | Ngắn, có approval nếu cần | Theo data policy |
| GPU/large compute | Ngắn hơn nếu không có task active | Theo budget/approval | Cache/dataset có vòng đời riêng |

Các khoảng thời gian là **ví dụ để xây policy**, không phải ngưỡng bắt buộc. Workspace chứa dữ liệu hạn chế có thể cần quy tắc retention khác hẳn workspace dùng synthetic fixtures.

### 4.3. Cảnh báo trước khi hết hạn

Một UX tốt thông báo thời điểm suspend dự kiến; thời điểm workspace/volume hết hạn; dữ liệu nào sẽ giữ/xóa; cách gia hạn hợp lệ và giới hạn tối đa; cách push/backup source chưa commit theo contract; người/nhóm hỗ trợ. Không dùng một cảnh báo chung “workspace sắp bị xóa” nếu thực tế chỉ suspend compute. Phải phân biệt **stop compute, giữ storage, xóa workspace và deprovision dependencies**.

### 4.4. Gia hạn cần có điều kiện

Gia hạn có thể kiểm tra owner còn active và thuộc team được phép; workspace vẫn gắn project/repo được hỗ trợ; budget/quota còn phù hợp; data classification và region không thay đổi; resource có hoạt động hoặc lý do được công bố; exception có approver, scope và expiry. Không để nút **Extend** tạo quyền giữ tài nguyên vô hạn. Có thể giới hạn số lần gia hạn, thời gian tổng và yêu cầu approval với workspace lớn hoặc chi phí cao.

## 5. Định cỡ tài nguyên theo workload

Không nên dùng một cấu hình CPU/RAM duy nhất cho mọi repository. Frontend nhẹ, Java monorepo, Python data pipeline và GPU notebook có đặc điểm tài nguyên rất khác nhau.

### 5.1. Các chiều tài nguyên cần xét

| Tài nguyên | Ảnh hưởng tới developer | Cách đo/ước lượng | Lỗi khi cấp thiếu |
|---|---|---|---|
| **CPU** | Compile, test, language server, parallel tasks | CPU request/usage, throttling, run duration | Build chậm, test timeout |
| **RAM** | IDE, compiler, browser, test workers, caches | Working set, peak, OOM events | Process bị kill, IDE treo |
| **Persistent storage** | Source, home, local commits, settings | GB used, growth rate, snapshot size | Không ghi được file, rebuild lỗi |
| **Ephemeral storage** | Writable layer, tmp, build output | Disk usage, eviction events | Pod bị eviction hoặc hết disk |
| **IOPS/throughput** | Package install, build cache, database | Read/write latency, IOPS | Build chậm dù CPU còn rảnh |
| **Network** | Clone, registry, remote IDE, DB calls | Throughput, RTT, egress volume | Clone/install chậm, timeout |
| **GPU/accelerator** | ML, rendering, specialized compute | Device utilization, memory, queue time | Không chạy được hoặc lãng phí GPU |
| **Connection capacity** | DB pools, queue consumers, API calls | Active connections, rate limits | Connection refused/throttling |
| **Cache capacity** | Dependency/build reuse | Hit ratio, size, eviction | Rebuild tải lại nhiều lần |
| **Node/VM capacity** | Khả năng scheduler cấp workspace | Allocatable CPU/RAM, fragmentation | Pending, queue time |

Một workspace có thể không tốn nhiều CPU nhưng vẫn có chi phí đáng kể vì volume lớn, snapshot, NAT gateway hoặc log ingestion. **Chỉ theo dõi CPU utilization không cho bức tranh chi phí đầy đủ.**

### 5.2. Resource profile tham khảo

| Profile | CPU tham khảo | RAM tham khảo | Persistent disk tham khảo | Ví dụ |
|---|---:|---:|---:|---|
| **Small** | 2 vCPU | 4 GiB | 15 GiB | Frontend, API nhỏ |
| **Medium** | 4 vCPU | 8 GiB | 30 GiB | Backend service, test cơ bản |
| **Large** | 8 vCPU | 16 GiB | 60 GiB | Monorepo, build nhiều module |
| **XL** | 16 vCPU | 32 GiB | 100 GiB | Build/test nặng hoặc data workflow |
| **GPU/specialized** | Theo accelerator | Theo workload | Theo dataset policy | ML, rendering, native build |

Các con số là **điểm khởi đầu minh họa**, không phải sizing chuẩn ngành hoặc cam kết hiệu năng. Cần đo trên workload thực, kiến trúc CPU, filesystem, IDE và test suite. Một profile large có thể phù hợp build Java nhưng lãng phí cho frontend; GPU profile cần xét cả VRAM, driver, scheduler và thời gian chờ accelerator.

### 5.3. Đo trước khi nâng profile

Khi developer báo build chậm, kiểm tra:

1. CPU throttling hay CPU thực sự bận?
2. RAM peak và OOM có xảy ra không?
3. Disk I/O, cache miss hoặc registry download có phải nút thắt?
4. Remote IDE RTT và filesystem mount có làm chậm thao tác?
5. Build có thể parallelize/cached tốt hơn thay vì chỉ tăng CPU?
6. Test có đang dùng shared DB/broker quá tải?
7. Profile có bị oversubscribed trên node không?

Tăng CPU/RAM có thể giải quyết thiếu tài nguyên nhưng không sửa được DNS chậm, cache lạnh, IOPS thấp hoặc build graph kém hiệu quả. Nên dùng **evidence-based resizing** và ghi nhận hiệu quả trước/sau.

### 5.4. Phân biệt request, limit và usage

- **Request** là mức tài nguyên scheduler dùng để đặt chỗ/đảm bảo khả năng cấp phát theo nền tảng.
- **Limit** là giới hạn runtime có thể áp dụng cho container/workload.
- **Usage** là lượng tài nguyên thực tế được dùng theo thời gian.
- **Peak** là mức đỉnh, có thể quan trọng hơn trung bình với RAM.
- **Allocatable** là phần node capacity có thể cấp cho workload sau khi trừ phần dành cho hệ thống.

Nếu request quá cao, scheduler có thể không xếp được workspace dù usage trung bình thấp. Nếu request quá thấp, node bị oversubscribe và nhiều workspace cùng tranh tài nguyên. Nếu limit RAM thấp hơn peak, process có thể OOM; nếu CPU limit quá chặt, compile/test có thể bị throttling.

## 6. Ví dụ Kubernetes: requests, limits và ephemeral storage

Đoạn YAML dưới đây minh họa cấu hình tài nguyên cho một container workspace. Nó **không phải cấu hình hoàn chỉnh** cho cluster hoặc sản phẩm workspace cụ thể.

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: checkout-workspace
  namespace: dev-workspaces
  labels:
    app: dev-workspace
    team: commerce
    cost-center: cc-commerce
spec:
  containers:
    - name: ide
      image: registry.example.org/dev/node-api:approved
      resources:
        requests:
          cpu: "2"
          memory: "4Gi"
          ephemeral-storage: "5Gi"
        limits:
          cpu: "4"
          memory: "8Gi"
          ephemeral-storage: "12Gi"
      volumeMounts:
        - name: workspace-data
          mountPath: /workspace
  volumes:
    - name: workspace-data
      persistentVolumeClaim:
        claimName: checkout-workspace-pvc
~~~

Giải thích:

- Request CPU/RAM giúp scheduler đánh giá khả năng đặt Pod; không phải cam kết workload luôn nhận chính xác mức usage đó.
- Limit CPU có thể dẫn tới throttling khi vượt mức; limit RAM thường dẫn tới OOM kill khi container vượt giới hạn.
- Ephemeral storage limit không thay thế quota persistent volume.
- PVC có vòng đời và chi phí riêng; xóa Pod không tự xóa PVC.
- Labels hỗ trợ attribution và reporting nhưng không tự thu tiền hoặc áp budget.
- Namespace, ResourceQuota, LimitRange, admission policy và scheduler configuration có thể bổ sung guardrail.

### 6.1. ResourceQuota và LimitRange

Một namespace workspace có thể áp tổng quota và default resource requests/limits. Ví dụ:

~~~yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: workspace-team-quota
  namespace: dev-workspaces-commerce
spec:
  hard:
    requests.cpu: "80"
    requests.memory: 160Gi
    limits.cpu: "120"
    limits.memory: 240Gi
    persistentvolumeclaims: "40"
    requests.storage: 1Ti
    pods: "40"
~~~

Quota là **giới hạn tổng trong namespace**, không phải lời hứa team luôn nhận đủ capacity. Node capacity, storage class, topology, quota cluster và policy khác vẫn có thể khiến request pending. Resource keys/units phải khớp Kubernetes version và cấu hình cluster thực tế.

### 6.2. Quota không thay thế công bằng scheduler

Một team có thể có quota 80 CPU nhưng chiếm phần lớn node trong giờ cao điểm. Scheduler cần xét priority, capacity, taints/tolerations, affinity, topology và fairness. Quota giới hạn mức tiêu thụ tối đa; **fair scheduling quyết định ai được chạy khi tài nguyên khan hiếm**.

## 7. Quota, fairness và kiểm soát cạnh tranh tài nguyên

### 7.1. Các cấp quota

| Cấp | Ví dụ giới hạn | Mục đích |
|---|---|---|
| **Per-user** | 2 workspace active, 1 large profile | Ngăn một người vô tình tạo quá nhiều |
| **Per-team** | Tổng 80 vCPU, 160 GiB RAM, 1 TiB volume | Kiểm soát ngân sách và capacity |
| **Per-project** | Tối đa 10 preview/workspace liên quan | Tránh project tạo tài nguyên không giới hạn |
| **Per-profile** | GPU chỉ cho nhóm đủ điều kiện | Bảo vệ tài nguyên chuyên dụng |
| **Per-region** | Giới hạn số workspace ở region | Quản lý capacity và data residency |
| **Global platform** | Giới hạn toàn cluster/account | Bảo vệ nền tảng và headroom |
| **Concurrency** | Số build/test job chạy đồng thời | Hạn chế tranh chấp CPU/network |

Quota nên có **soft warning** trước khi tới ngưỡng và hard limit cho tài nguyên có rủi ro/chi phí cao. Portal cần hiển thị current usage, reserved capacity, pending requests và cách giải phóng hoặc xin tăng quota.

### 7.2. Hard quota và soft quota

- **Hard quota:** request vượt ngưỡng bị từ chối hoặc xếp hàng theo policy.
- **Soft quota:** ngưỡng cảnh báo; có thể cho phép burst nếu capacity và budget còn.
- **Burst allowance:** phần dùng vượt baseline trong thời gian/điều kiện giới hạn.
- **Reservation:** tài nguyên được dành trước cho team/workload quan trọng; có thể phát sinh chi phí cơ hội nếu không sử dụng.

Không để soft quota trở thành unlimited quota. Burst phải có mức tối đa, thời gian, owner và cơ chế thu hẹp khi capacity giảm.

### 7.3. Fairness khi nhiều nhóm cùng yêu cầu

Các chiến lược thường gặp:

- **Fair-share theo team:** chia capacity theo trọng số hoặc baseline đã thống nhất.
- **Priority classes:** incident/on-call hoặc release-critical có ưu tiên được duyệt.
- **Queueing:** xếp hàng khi thiếu capacity thay vì retry tạo Pod liên tục.
- **Preemption:** thu hồi workload có thể gián đoạn để nhường chỗ cho workload ưu tiên, chỉ khi dữ liệu và task an toàn.
- **Burst pools:** capacity bổ sung cho nhu cầu đột biến, có giới hạn chi phí.
- **Reservation windows:** dành capacity theo lịch workshop, migration hoặc sự kiện.

Preemption workspace có thể làm mất process đang chạy; chỉ áp dụng khi có thể suspend/checkpoint hoặc user đã biết chính sách. Không coi mọi workspace là stateless chỉ vì compute có thể tạo lại.

### 7.4. Quota dựa trên nhu cầu và mức sử dụng

Không chia quota đều cho mọi team nếu workload khác nhau. Một nhóm frontend có thể cần nhiều workspace nhỏ; nhóm data cần ít workspace nhưng mỗi workspace lớn/GPU. Hãy xét số developer và task song song, profile/architecture, mức sử dụng peak và thời gian chờ, data classification/region, cost center/budget, seasonality và SLO cấp phát.

Quota cần được review theo chu kỳ, có lịch sử thay đổi và lý do. Tăng quota không tự động giải quyết capacity; đôi khi phải tối ưu cache, giảm request hoặc bổ sung node.

## 8. Capacity planning và autoscaling

Capacity planning trả lời **cần bao nhiêu tài nguyên và ở đâu** để đáp ứng nhu cầu với mức dịch vụ đã hứa.

### 8.1. Tách nhu cầu khỏi capacity

~~~text
Peak requested CPU = sum(request CPU của workspace có thể chạy đồng thời)
Peak requested RAM = sum(request RAM của workspace có thể chạy đồng thời)

Required allocatable capacity
  = forecasted peak requests
  + operational headroom
  + reserved capacity for critical workloads
~~~

Đây là công thức tư duy, không phải phép tính sizing hoàn chỉnh. Cần xét node packing, bin-packing fragmentation, architecture/GPU pools, system overhead, autoscaler delay, storage capacity và vùng lỗi. Không cộng đơn giản usage trung bình rồi mua đúng số đó.

### 8.2. Headroom và fragmentation

Giữ headroom giúp xử lý peak, rollout và node failure, nhưng headroom quá lớn làm tăng chi phí nhàn rỗi. Một cluster có tổng CPU còn dư vẫn có thể không đặt được workspace large vì CPU/RAM phân tán trên nhiều node, không có node phù hợp; Pod cần architecture/GPU/zone cụ thể; taint/toleration hoặc affinity thu hẹp node pool; volume không attach được ở zone phù hợp; hoặc requests vượt phần allocatable của từng node.

Capacity dashboard nên phân biệt **tổng capacity, allocatable, requested, actual usage, pending và unallocated fragmentation**.

### 8.3. Autoscaling nhiều lớp

| Lớp | Cơ chế | Điều cần theo dõi |
|---|---|---|
| Workspace controller | Tạo/suspend/delete theo lifecycle | Pending count, operation latency |
| Pod/VM scheduler | Đặt workload lên node/host | Fit, priority, affinity, queue |
| Cluster/node autoscaler | Thêm/bớt node theo pending demand | Scale-up delay, node cost, scale-down blockers |
| Storage autoscaling | Tăng volume hoặc provision disk | Growth, IOPS, quota, retention |
| Dependency scaling | Cấp thêm DB/queue/cache capacity | Connection/throughput quota, tenant load |
| Gateway/IDE scaling | Tăng gateway/connection capacity | Session count, RTT, reconnects |

Autoscaling compute không tự mở rộng database, network egress, storage throughput hoặc IDE gateway. Nút thắt có thể chuyển từ CPU sang dependency khác sau khi tăng workspace capacity.

### 8.4. Scale down phải tôn trọng lifecycle

Node autoscaler có thể không scale down khi node chứa Pod không thể evict, local storage hoặc workload có disruption constraints. Cần phối hợp workspace controller drain/suspend theo policy; PodDisruptionBudget và khả năng checkpoint nếu phù hợp; persistent volume detach/attach và data consistency; scheduler có nơi đặt lại Pod; hạn chế vòng lặp scale-up/scale-down do workload burst.

Không đặt PodDisruptionBudget để giữ mọi workspace luôn chạy nếu mục tiêu là autosuspend; cũng không ép eviction workspace đang ghi dữ liệu mà không có contract.

### 8.5. Dự báo nhu cầu

Sử dụng dữ liệu lịch sử về workspace active theo giờ/ngày/team; create/resume requests và P50/P95 queue time; profile distribution và CPU/RAM/storage peak; workshop, onboarding, release windows; tỷ lệ suspend/resume và thời gian tồn tại; growth của image/cache, volumes, snapshots và logs.

Forecast nên có **kịch bản thấp/cơ sở/cao** và ghi rõ giả định. Nếu số developer tăng 20%, không thể mặc định compute tăng đúng 20%; số workspace đồng thời, profile mix và cache reuse có thể thay đổi.

## 9. Autosuspend, resume và tiết kiệm compute

Autosuspend giảm compute idle nhưng cần thiết kế để không phá vỡ task đang chạy.

### 9.1. Quy trình suspend

1. Xác định workspace idle theo policy và loại trừ task có deadline đang chạy.
2. Gửi cảnh báo hoặc cho khoảng grace period.
3. Dừng process/IDE server graceful nếu hỗ trợ.
4. Xử lý credential leases/network permissions theo policy.
5. Xác minh source/volume được giữ đúng contract.
6. Giải phóng compute và cập nhật state/usage.
7. Giữ storage/dependencies theo TTL riêng, không mặc định tất cả đều còn.

### 9.2. Quy trình resume

1. Xác minh user, workspace owner, policy và maximum lifetime.
2. Kiểm tra quota/budget/capacity.
3. Cấp compute và mount đúng persistent volume.
4. Refresh credential, network binding và dependency lease nếu cần.
5. Chạy health/doctor checks và xác nhận source còn nguyên.
6. Chỉ báo READY khi IDE có thể kết nối và smoke test đạt.

### 9.3. Compute giảm nhưng tổng chi phí có thể còn

Suspend thường giảm compute workspace, nhưng có thể còn persistent disk, snapshots/backup, managed DB/cache/queue sandbox, IP/NAT/load balancer/gateway, registry/cache storage và log/trace retention. Portal cần hiển thị **ước lượng chi phí giữ khi suspended** nếu rate card đủ tin cậy. Nếu không, nói rõ khoản chưa tính được; không ghi “free khi suspend” khi storage vẫn tính phí.

### 9.4. Tối ưu idle timeout bằng dữ liệu

Đo tỷ lệ workspace được suspend rồi resume trong vài phút; resume latency P50/P95; task bị gián đoạn hoặc file chưa lưu; compute hours saved; storage/dependency costs còn lại; support tickets liên quan autosuspend. Nếu nhiều workspace resume ngay sau autosuspend, timeout có thể quá ngắn. Nếu workspace idle nhiều giờ trước khi suspend, có thể giảm compute idle mà ít ảnh hưởng. Thử nghiệm theo profile/team và công bố chính sách trước khi áp dụng rộng.

## 10. Hiểu cấu trúc chi phí workspace

Một hóa đơn workspace có thể đến từ nhiều meter và hệ thống. Để tối ưu đúng, cần biết **đơn vị tính, nguồn dữ liệu và cách phân bổ** của từng loại.

### 10.1. Những thành phần chi phí thường gặp

| Thành phần | Đơn vị tính có thể gặp | Ví dụ nguồn |
|---|---|---|
| **Compute** | vCPU-hour, memory GiB-hour, VM-hour | VM/Pod/node pool |
| **GPU** | Accelerator-hour, GPU memory tier | GPU node pool hoặc managed service |
| **Persistent storage** | GB-month, IOPS, throughput, snapshot GB-month | PVC, block/object storage |
| **Ephemeral disk** | Disk capacity/host-hour hoặc nằm trong compute price | Node local SSD, container storage |
| **Network egress** | GB, region transfer, NAT processing | Gateway, NAT, public internet |
| **Load balancer/IP** | Hour, rule, request, data processed | IDE gateway, preview endpoint |
| **Registry/cache** | Stored GB, request, data transfer | Image registry, artifact cache |
| **Dependencies** | DB instance-hour, storage, connection, request | Database/cache/queue sandbox |
| **Observability** | Ingested GB, indexed GB, retention | Logs, metrics, traces |
| **License** | User/month, concurrent session, feature tier | IDE/remote development service |
| **Control plane** | Shared platform overhead | API, scheduler, provisioner, support |

Provider có rate card và cách tính khác nhau. Có dịch vụ tính theo usage, có dịch vụ tính theo reserved capacity hoặc minimum charge; một số chi phí được gộp trong node/cluster. **Không dùng một đơn giá giả định như giá thực tế** nếu chưa có rate card nội bộ.

### 10.2. Direct cost, shared cost và opportunity cost

- **Direct cost:** có thể gắn trực tiếp với workspace/resource ID, như VM-hour hoặc volume GB-month.
- **Shared cost:** cluster control plane, shared registry cache, gateway, observability và support.
- **Opportunity cost:** capacity được reserve nhưng không dùng, khiến nhóm khác phải chờ hoặc platform phải mua thêm node.

Một workspace không dùng CPU vẫn có thể tạo shared cost hoặc chiếm reservation. Ngược lại, không nên tính toàn bộ chi phí cluster cho một workspace dựa trên CPU usage đơn lẻ nếu node còn chứa nhiều tenant khác.

### 10.3. Chi phí theo trạng thái

| Trạng thái | Compute | Storage | Dependency | Network/observability |
|---|---|---|---|---|
| Active | Thường có | Có | Có thể có | Có thể có |
| Idle chưa suspend | Vẫn có thể tính | Có | Có | Có thể có |
| Suspended | Thường giảm mạnh hoặc dừng | Thường còn | Theo lease riêng | Có thể còn gateway/IP/log |
| Deleted | Phải dừng sau cleanup | Có thể còn nếu retention | Phải cleanup hoặc retain có chủ đích | Có thể còn dữ liệu lịch sử |

Đây là mô hình khái quát. Một nền tảng có thể tính phí giữ VM stopped, reservation, snapshot hoặc managed resource theo cách riêng. Cần xác minh billing export và trạng thái provider.

## 11. Cost allocation: gắn chi phí với đúng owner

Muốn trả lời “team nào tạo chi phí workspace?”, mỗi tài nguyên cần metadata đủ bền vững để nối **resource → workspace → project → team → cost center/budget**.

### 11.1. Bộ nhãn và metadata đề xuất

| Field | Ví dụ | Dùng cho |
|---|---|---|
| workspace_id | ws-174 | Nhận diện workspace |
| owner_principal | user:default/dev-a | Chủ sở hữu thao tác |
| team | commerce | Nhóm chịu trách nhiệm |
| component_ref | component:default/checkout-api | Service catalog mapping |
| project_id | commerce-checkout | Tổng hợp project |
| cost_center | cc-commerce | Kế toán/FinOps |
| environment | development | Phân biệt dev/staging/prod |
| profile | java-large@2026.12 | Phân tích profile |
| region | approved-dev-region | Phân tích địa lý/capacity |
| resource_type | workspace-vm, pvc, db-sandbox | Meter/cost category |
| operation_id | op-562 | Nối provisioning và billing |
| created_at/deleted_at | timestamp | Tính thời gian sử dụng |
| allocation_policy | direct, shared, amortized | Cách phân bổ |

Metadata ví dụ không phải nhãn chuẩn của cloud provider. Cần chọn tên, độ dài và quy tắc tương thích với hệ thống billing/tagging thực tế.

### 11.2. Quy tắc ownership

- Owner phải tồn tại và có thể resolve tại thời điểm tạo.
- Team/cost center lấy từ nguồn có thẩm quyền hoặc xác nhận qua policy, không tin client tự gửi.
- Workspace đổi owner/team cần lưu lịch sử; không ghi đè làm mất khả năng giải thích hóa đơn quá khứ.
- Resource phụ thuộc kế thừa mapping từ workspace hoặc có owner riêng nếu vòng đời độc lập.
- Shared resource có cost owner và allocation rule riêng, không gán toàn bộ cho user tạo đầu tiên.
- Resource không có owner phải được gắn trạng thái **unallocated/orphaned** và đưa vào reconciliation.

### 11.3. Một workspace có nhiều provider resources

Ví dụ workspace ws-174 có VM, PVC, gateway, DB sandbox và cache. Billing export có thể ghi từng resource bằng ID khác nhau. IDP cần lưu mapping:

~~~text
workspace ws-174
  -> compute vm-921
  -> volume pvc-174
  -> database sandbox-db-273
  -> gateway endpoint gw-41
  -> credential lease lease-884
~~~

Nếu một database được nhiều workspace dùng chung, không thể gán toàn bộ database cost cho một workspace. Có thể allocation theo usage (storage/requests/connections), quota reservation hoặc quy tắc chia sẻ đã công bố. Phải nêu **độ chính xác và giả định** của cách phân bổ.

### 11.4. Shared platform overhead

~~~text
Total workspace platform cost
  = directly attributable resource cost
  + allocated shared platform overhead
  + approved reservation/idle capacity allocation
~~~

Shared overhead có thể phân bổ theo workspace active hours, resource requests, số session, số developer hoặc tỷ trọng cố định theo team. Không có công thức duy nhất. Chọn cách **công bằng, dễ giải thích và ổn định**, ghi rõ policy/version, tránh thay đổi hồi tố mà không thông báo.

## 12. Showback, chargeback và unit economics

### 12.1. Showback và chargeback khác nhau

- **Showback:** hiển thị chi phí và usage cho team để họ hiểu, dự báo và tối ưu; không nhất thiết chuyển ngân sách/kế toán.
- **Chargeback:** phân bổ hoặc tính chi phí vào budget/cost center của team theo quy trình tài chính.
- **Shared-cost allocation:** phân chia phần hạ tầng dùng chung theo quy tắc.

Nên bắt đầu bằng showback đáng tin trước khi chargeback. Nếu số liệu chưa có resource attribution hoặc shared cost còn ước lượng thô, chargeback dễ tạo tranh luận và hành vi tối ưu sai.

### 12.2. Đơn vị kinh tế hữu ích

| Unit metric | Cách tính gợi ý | Câu hỏi |
|---|---|---|
| **Cost per active workspace-hour** | Workspace cost / active workspace hours | Một giờ làm việc có chi phí bao nhiêu? |
| **Cost per productive workspace-hour** | Workspace cost / giờ productive theo định nghĩa | Chi phí cho thời gian thực sự làm việc |
| **Cost per developer-month** | Tổng cost phân bổ / số developer active trong tháng | Chi phí nền tảng bình quân |
| **Cost per first successful setup** | Cost onboarding/workspace / số setup thành công | Onboarding có hiệu quả không? |
| **Idle compute cost ratio** | Compute idle cost / tổng compute cost | Lãng phí do workspace idle |
| **Suspended storage cost** | Storage/snapshot cost khi suspended | Dừng compute còn tốn bao nhiêu |
| **Cost per build/test run** | Compute+dependency cost / số run hợp lệ | Tác vụ build/test có hiệu quả? |
| **Cost per team/project** | Direct + allocated shared cost | Nhóm nào tạo nhu cầu tài nguyên? |

Định nghĩa **productive hour** phải dựa trên trạng thái tác vụ hoặc tiêu chí được công bố, không suy từ số lần gõ phím. Có thể dùng “workspace ready và một test/build task thành công trong session” làm proxy, nhưng phải ghi rõ đây là proxy chứ không phải đo năng suất cá nhân.

### 12.3. Ví dụ tính toán đơn giản

Giả sử một workspace có compute 8 giờ/ngày × 20 ngày × 0,20 đơn vị tiền/giờ; storage 30 GB × 0,02 đơn vị tiền/GB-ngày × 30 ngày; shared overhead phân bổ 5 đơn vị tiền/tháng.

~~~text
Compute cost = 8 × 20 × 0.20 = 32
Storage cost = 30 × 0.02 × 30 = 18
Shared overhead = 5
Estimated monthly total = 32 + 18 + 5 = 55 units
~~~

Đơn giá trên **chỉ là số giả định để minh họa công thức**, không phải giá của nhà cung cấp hoặc tổ chức. Ví dụ chưa tính egress, snapshots, DB sandbox, license, tax/discount, minimum charge hoặc reservation. Trong thực tế phải dùng billing export và rate card đã xác minh.

### 12.4. Vì sao “chi phí trên workspace” chưa đủ?

Hai workspace có thể có cost giống nhau nhưng giá trị khác: một workspace build monorepo trong 20 phút và hoàn tất test; một workspace chờ registry/network 3 giờ rồi thất bại. Nếu chỉ tối ưu chi phí/workspace-hour, nền tảng có thể giảm RAM hoặc autosuspend quá sớm khiến task không hoàn thành. Cần nhìn **cost per successful developer task** cùng latency, reliability và support tickets.

## 13. Budget, cảnh báo và hành động khi vượt ngưỡng

### 13.1. Budget khác quota

- **Budget** là giới hạn hoặc kế hoạch chi tiêu trong một kỳ.
- **Quota** là giới hạn tài nguyên/usage được cấp cho user/team/project.
- **Rate limit** giới hạn tốc độ hoặc số thao tác.
- **Capacity** là khả năng vật lý/dịch vụ có thể cung cấp.

Team có thể còn budget nhưng hết quota; hoặc còn quota nhưng account/region hết capacity. Portal cần phân biệt nguyên nhân.

### 13.2. Ngưỡng cảnh báo đề xuất

| Mức | Hành động |
|---|---|
| Forecast warning | Dự báo cuối kỳ vượt budget; thông báo owner và FinOps |
| 70–80% consumed | Cảnh báo và hiển thị cost drivers chính |
| 90% consumed | Review profile/idle/storage; hạn chế burst tùy policy |
| 100% consumed | Chặn hoặc yêu cầu approval cho resource mới có chi phí cao, theo policy |
| Unexpected spike | Alert bất thường dù chưa chạm budget |

Các ngưỡng là ví dụ; không phải mặc định cho mọi team. Budget alert thường có độ trễ do billing export, nên không phải cơ chế ngăn chi phí theo thời gian thực. Cần quota/runtime limits để kiểm soát mức dùng tức thời.

### 13.3. Hành động vượt budget phải có thứ tự

1. Xác định chi phí tăng từ compute, storage, egress, DB, snapshots, logs hay license.
2. Xác định resource/workspace/team owner và thời gian tăng.
3. Kiểm tra task quan trọng đang chạy trước khi suspend/resize.
4. Đề xuất giảm profile, dọn cache an toàn, suspend idle hoặc xóa resource hết hạn.
5. Nếu cần giữ resource vì incident/deadline, dùng exception có owner, lý do và expiry.
6. Thông báo tác động tới developer và ghi nhận quyết định.
7. Theo dõi cost sau thay đổi và kiểm tra task success không suy giảm.

Không tự động xóa volume chỉ vì budget vượt ngưỡng. Dữ liệu chưa push, snapshot cần retention hoặc dependency đang dùng có thể bị mất.

### 13.4. Forecasting và anomaly detection

Có thể phát hiện compute-hour tăng bất thường so với số developer/workspace; storage tăng dù compute không đổi; egress tăng sau khi thêm dependency; workspace giữ GPU lâu với utilization thấp; DB sandbox hoặc NAT gateway có cost tăng không tương ứng usage; chi phí tăng sau khi đổi autosuspend/retention. Alert cần baseline, seasonality, mức tin cậy và owner. Một đợt onboarding/workshop có thể tạo spike hợp lệ; không tự động suspend mọi workspace chỉ dựa trên một ngưỡng thống kê.

## 14. Tối ưu chi phí mà không làm hỏng Developer Experience

### 14.1. Các đòn bẩy

| Đòn bẩy | Tác động chi phí | Rủi ro UX cần theo dõi |
|---|---|---|
| Autosuspend idle | Giảm compute idle | Resume latency, task interruption |
| Profile right-sizing | Giảm CPU/RAM cấp dư | Build/test chậm, OOM |
| Cache reuse | Giảm network/build time và compute | Cache poisoning, stale artifacts |
| Image prebuild | Giảm bootstrap time | Image storage, update/patch burden |
| Storage lifecycle | Giảm disk/snapshot cost | Mất file chưa push hoặc cache cần thiết |
| Resource TTL/cleanup | Giảm tài nguyên mồ côi | Xóa nhầm sandbox còn dùng |
| Shared services | Giảm số instance | Tenant isolation, noisy neighbor |
| Scheduling/packing | Tăng hiệu quả node | Contention và tail latency |
| Region selection | Có thể giảm latency/egress | Data residency và capacity |
| Budget visibility | Thay đổi hành vi tạo tài nguyên | Tránh gây áp lực tối ưu sai |

### 14.2. Right-sizing dựa trên phân vị

Không nên chọn profile theo một lần đo peak bất thường hoặc chỉ average. Có thể xem P50/P90/P95 usage theo project type và tác vụ, sau đó chọn request/limit có headroom hợp lý. Với RAM, OOM và peak quan trọng; với CPU, throttling và task duration quan trọng; với storage, growth rate và cache rebuild cost quan trọng.

Thay đổi profile nên thử với nhóm pilot, đo thời gian bootstrap/resume, build/test P50/P95, OOM/throttling/eviction, developer task completion và chi phí thực theo meter.

### 14.3. Cache và image prebuild

Cache giảm tải registry, build time và network egress nhưng có thể chiếm storage. Cần phân tách cache theo trust level/tenant nếu có thể ghi; dùng key/version và integrity checks; TTL/eviction dựa trên last access và khả năng tái tạo; không lưu secret hoặc dữ liệu restricted trong cache dùng chung; theo dõi hit ratio, storage GB-month và thời gian tiết kiệm.

Image prebuild rút ngắn bootstrap nhưng image phải được scan, có provenance, cập nhật và cleanup phiên bản cũ. Giữ mọi image cũ mãi mãi sẽ chuyển chi phí từ compute sang registry storage.

### 14.4. Storage lifecycle phải phân biệt source, cache và artifact

| Loại dữ liệu | Chính sách gợi ý |
|---|---|
| Source chưa push/local commits | Cảnh báo, persistence hoặc backup theo contract |
| Dependency cache | Có thể evict/rebuild, quota và TTL |
| Build artifacts | Giữ theo nhu cầu test/debug và retention |
| IDE settings | Giữ phần cá nhân cần thiết, giới hạn dung lượng |
| Logs/traces | Retention ngắn theo policy, redaction |
| Database volume | TTL riêng, snapshot/backup theo yêu cầu |
| Dataset restricted | Region, owner, access và deletion policy riêng |

Không dùng một TTL duy nhất cho mọi loại dữ liệu. Cần thông báo rõ điều gì sẽ bị xóa khi user chọn **Delete workspace**.

## 15. Đưa resource profile và budget vào self-service workflow

Developer không nên phải tự tính CPU/RAM, biết giá node hoặc đoán quota trước khi tạo workspace. IDP có thể chuyển những lựa chọn hạ tầng thành **profile dễ hiểu, giới hạn rõ và ước lượng chi phí**.

### 15.1. Development profile có version

Một profile có thể mô tả:

| Field | Mục đích |
|---|---|
| Profile name/version | Nhận diện cấu hình được hỗ trợ |
| Project type | Frontend, API, Java monorepo, data/ML |
| CPU/RAM/storage | Request, limit, persistent disk và ephemeral disk |
| Architecture/region | Node pool/region được phép |
| GPU class | Loại accelerator và quota nếu cần |
| Idle policy | Suspend timeout và ngoại lệ task dài |
| Maximum lifetime | TTL và điều kiện gia hạn |
| Storage retention | Thời hạn giữ volume/snapshot sau suspend/delete |
| Dependency bindings | DB/cache/queue sandbox liên kết |
| Cost owner | Team/project/cost center |
| Budget class | Ngưỡng và policy chi phí |
| Support owner | Team vận hành và tài liệu |

### 15.2. Ví dụ YAML profile

Đây là **schema minh họa do tổ chức tự thiết kế**, không phải API mặc định của Kubernetes hay Backstage:

~~~yaml
apiVersion: platform.example/v1
kind: WorkspaceProfile
metadata:
  name: java-monorepo-large
  version: "2026.12"
spec:
  projectType: java-monorepo
  resources:
    requests:
      cpu: "8"
      memory: "16Gi"
    limits:
      cpu: "12"
      memory: "24Gi"
    persistentStorage: "60Gi"
    ephemeralStorage: "12Gi"
  placement:
    regions:
      - approved-dev-region-a
    architecture:
      - amd64
  lifecycle:
    idleSuspendMinutes: 45
    maxLifetimeHours: 168
    volumeRetentionHoursAfterExpiry: 72
  quota:
    maxActivePerUser: 2
    maxActivePerTeam: 20
  cost:
    owner: team:commerce
    costCenter: cc-commerce
    budgetClass: engineering-standard
  support:
    ownerGroup: group:platform-developer-experience
~~~

Các giá trị là ví dụ; phải xác minh khả năng scheduler, region, storage class, quota và rate card thực tế. Profile version cần changelog và quy trình migration; không đổi cấu hình đang dùng mà không có đánh giá tác động.

### 15.3. Hành trình tạo workspace

1. Developer mở Component hoặc template trong service catalog.
2. IDP gợi ý profile phù hợp project type và yêu cầu dữ liệu.
3. Portal hiển thị CPU/RAM/storage, region, idle policy, TTL, quota còn lại và ước lượng cost nếu có rate card.
4. Backend xác minh identity, owner, quota, budget và policy.
5. Provisioner tạo compute, volume, network, dependency bindings và cost metadata.
6. Workspace bootstrap và chạy acceptance checks.
7. Portal hiển thị trạng thái, thời điểm suspend/expiry, cost estimate, usage và cách quản lý.
8. Khi user suspend/resume/resize/delete, backend cập nhật resource mapping, audit và billing attribution.

**Tạo workspace thành công** không có nghĩa dependency sandbox đã sẵn sàng hoặc task test đã hoàn tất. Trạng thái và lỗi của từng phần cần tách.

### 15.4. Trình bày giá mà không gây hiểu nhầm

Portal có thể hiển thị:

- **Estimated hourly cost** cho compute profile.
- **Estimated storage cost** theo volume size và retention.
- **Estimated suspended cost** nếu còn storage/gateway/dependencies.
- Các khoản **not included** như egress, managed DB usage hoặc shared overhead chưa đo chính xác.
- Budget owner, quota còn lại và thời điểm dữ liệu billing được cập nhật.

Không hiển thị một con số duy nhất như “$0.20/hour” nếu nó chỉ tính CPU mà bỏ qua RAM, disk, NAT, DB hoặc license. Ghi rõ **ước lượng, giả định, nguồn rate card và timestamp**.

## 16. Cost visibility và dashboard cho developer/team/platform

Không phải mọi người đều cần cùng mức chi tiết. Developer cần biết workspace của mình tiêu thụ gì; team lead cần biết tổng theo project; FinOps cần đối chiếu billing export; platform cần capacity và cost drivers.

### 16.1. Ba góc nhìn

| Người dùng | Thông tin hữu ích | Hành động |
|---|---|---|
| **Developer** | Workspace active/idle/suspended, profile, storage used, expiry, estimate | Suspend, resize, cleanup, gia hạn |
| **Team lead/service owner** | Cost theo Component/profile, workspace count, quota, idle/storage trends | Đề nghị profile/quota, cleanup, tối ưu |
| **Platform/FinOps** | Billing export, unallocated cost, shared overhead, capacity, forecast | Điều chỉnh policy, reservation, node pools |

### 16.2. Dashboard tối thiểu

Một dashboard workspace có thể có:

- Tổng compute hours theo trạng thái active/idle/suspended.
- CPU/RAM request so với actual usage P50/P95.
- Persistent storage theo team/profile và growth rate.
- Cost theo team/project/profile/region/resource type.
- Tỷ lệ resource có owner/cost center đầy đủ.
- Chi phí idle và suspended.
- Pending workspace requests và queue time.
- Orphaned resources, cleanup failures và age.
- Forecast cuối kỳ và budget variance.
- Developer task success, resume latency và support tickets.

Dashboard nên cho phép drill-down từ team → project → workspace → provider resource ID trong phạm vi quyền xem. Không hiển thị thông tin riêng tư hoặc cost của team khác cho người không được phép.

### 16.3. Độ mới và độ chính xác của dữ liệu

Billing data có thể đến trễ vài giờ hoặc vài ngày; usage telemetry có thể cập nhật nhanh hơn nhưng không phải hóa đơn. Nên tách:

- **Near-real-time usage:** CPU/RAM/storage/active sessions.
- **Estimated cost:** usage nhân rate card, có thể chưa gồm discounts/commitments/tax.
- **Provider billed cost:** số liệu từ billing export, có độ trễ và điều chỉnh.
- **Allocated cost:** billed cost sau khi áp quy tắc phân bổ shared cost.

Mỗi dashboard cần ghi timestamp, nguồn dữ liệu, currency, đơn vị và trạng thái estimate/final. Không so sánh estimate của hôm nay với invoice đã finalized như cùng một loại số.

### 16.4. Reconciliation

Theo chu kỳ, so sánh:

1. Workspace inventory của IDP.
2. Provider resource inventory.
3. Billing export/cost usage records.
4. Owner/team/cost center metadata.
5. Lifecycle operations đã hoàn tất.

Phát hiện resource provider không có workspace mapping, workspace đã delete nhưng resource còn tồn tại, resource có owner nhưng thiếu cost center, hoặc chi phí không gắn được meter. Những mục không phân bổ được phải hiện rõ là **unallocated**, không âm thầm chia đều cho các team.

## 17. Governance: owner, budget và ngoại lệ

### 17.1. RACI gợi ý

| Hoạt động | Platform team | Team/service owner | FinOps/Finance | Security |
|---|---|---|---|---|
| Thiết kế profile | R/A | C | C | C |
| Chọn profile cho project | C | R/A | I | C |
| Quota theo team | R | C | A/C | I |
| Cost allocation rules | R | C | A | I |
| TTL/cleanup policy | R/A | C | C | C |
| Data retention | C | R | I | A/C |
| Budget exception | C | R | A | C |
| Incident tài nguyên mồ côi | R/A | C | C | C |

R/A/C/I cần được tổ chức điều chỉnh theo mô hình thực tế. Điều quan trọng là mỗi profile, budget và exception có **owner chịu trách nhiệm**, không phải một trường metadata không ai theo dõi.

### 17.2. Budget exception

Một team cần workspace GPU trong 3 tuần để chạy thử mô hình có thể xin exception:

- Principal/team và project.
- Profile/resource class, region và số lượng workspace.
- Mục đích, thời gian, estimate cost và budget owner.
- TTL, idle policy và dữ liệu/dataset được dùng.
- Approver và thời điểm hết hiệu lực.
- Kế hoạch dừng, export artifact hợp lệ và cleanup.

Exception không biến thành quota vô hạn. Hết hạn phải review hoặc tự thu hồi theo policy; nếu cần tiếp tục, tạo request mới có lý do và cost forecast.

### 17.3. Tránh tối ưu cục bộ

Một team có thể giảm chi phí workspace bằng cách chuyển mọi build sang shared CI runner, nhưng chi phí CI tăng và queue time kéo dài. Hoặc giảm storage workspace rồi tải dependency mỗi lần, làm tăng egress và build time. FinOps cần nhìn **tổng chi phí của developer workflow**, không chỉ meter của workspace.

## 18. Runbook xử lý vấn đề tài nguyên và chi phí

### 18.1. Workspace idle vẫn tiêu tốn compute

**Triệu chứng:** dashboard cho thấy workspace ít session nhưng compute hours tiếp tục tăng.

**Cách xử lý:**

1. Kiểm tra định nghĩa idle, gateway/session signals và task marker.
2. Xác minh process nền có phải build/test dài hợp lệ hay không.
3. Kiểm tra controller có nhận event idle và suspend operation có bị lỗi không.
4. Kiểm tra Pod/VM có thực sự dừng hoặc bị giữ bởi reservation/provider state.
5. Nếu policy đúng nhưng controller lỗi, sửa lifecycle và đối chiếu compute billing.
6. Nếu idle threshold không phù hợp, thử nghiệm theo profile và đo resume/task interruption.

**Không làm:** suspend mọi workspace chỉ dựa trên CPU thấp.

### 18.2. Workspace không resume được vì hết capacity

**Triệu chứng:** user yêu cầu resume nhưng trạng thái pending kéo dài.

**Cách xử lý:**

1. Kiểm tra quota user/team, budget, node allocatable và pending reasons.
2. Xem profile cần architecture, GPU, region hoặc storage topology cụ thể không.
3. Phân biệt hết capacity toàn pool với fragmentation hoặc affinity constraint.
4. Áp queue/priority/fairness đã công bố; không bypass data residency.
5. Nếu có profile nhỏ hơn được phép, hiển thị trade-off và yêu cầu user chọn.
6. Cập nhật capacity forecast nếu queue time vượt SLO.

**Không làm:** cấp node/role production ngoài policy chỉ để xử lý một request pending.

### 18.3. Storage cost tăng dù workspace đã suspend

**Triệu chứng:** compute cost giảm nhưng tổng bill không giảm tương ứng.

**Cách xử lý:**

1. Phân tách PVC, snapshot, backup, cache, logs và dependency volumes.
2. Xác định storage owner, retention, last access và growth rate.
3. Kiểm tra cache có thể evict/rebuild hay source chưa push cần giữ.
4. Xác minh snapshots có retention hợp lệ hay là orphan.
5. Thông báo dữ liệu sắp hết hạn; chỉ xóa theo policy và đúng resource ID.
6. Đo storage cost sau cleanup và theo dõi tỷ lệ resume/rebuild thành công.

**Không làm:** xóa mọi volume của workspace suspended.

### 18.4. Team vượt budget

**Triệu chứng:** forecast vượt budget hoặc bill tăng bất thường.

**Cách xử lý:**

1. Phân rã cost theo compute, storage, egress, dependencies, gateway, logs và licenses.
2. Xác định top workspaces/profiles và thay đổi gần thời điểm tăng.
3. Kiểm tra idle hours, profile sizing, image/cache growth và orphan resources.
4. Trao đổi với cost owner về task đang chạy và deadline.
5. Đề xuất suspend idle, right-size, TTL/cleanup hoặc budget exception có hạn.
6. Đo tác động lên build/test time, task success và support tickets.

**Không làm:** giảm quota hàng loạt mà không phân biệt workload hoặc thông báo tác động.

### 18.5. Resource mồ côi sau khi workspace delete

**Triệu chứng:** workspace record đã deleted nhưng provider inventory còn disk, IP, DB hoặc role.

**Cách xử lý:**

1. Tra operation ID và mapping workspace → provider resource IDs.
2. Kiểm tra retention/legal hold và resource có consumer khác không.
3. Xác minh owner và quyền cleanup.
4. Reconcile trạng thái provider, thực hiện cleanup có kiểm soát.
5. Xác nhận resource không còn active và billing meter dừng theo nguồn.
6. Cập nhật state/error, alert nếu cleanup vượt SLA và sửa controller.

**Không làm:** xóa theo prefix tên hoặc chỉ vì resource không còn xuất hiện trong portal.

### 18.6. Developer bị autosuspend giữa build

**Triệu chứng:** workspace dừng khi compiler/test đang chạy.

**Cách xử lý:**

1. Kiểm tra idle detector có nhận biết process/task marker không.
2. Xác minh grace period và warning event có được gửi.
3. Kiểm tra checkpoint/log/artifact có được giữ theo contract.
4. Thêm loại task được miễn suspend có thời hạn và giới hạn, nếu cần.
5. Đo false-positive suspend và resume latency sau thay đổi.

**Không làm:** đặt mọi workspace thành never-suspend để tránh một trường hợp lỗi.

## 19. KPI: cân bằng FinOps và Developer Experience

| KPI | Định nghĩa gợi ý | Câu hỏi |
|---|---|---|
| **Cost per productive workspace-hour** | Tổng cost phân bổ / giờ productive theo proxy đã công bố | Chi phí cho thời gian hữu ích |
| **Idle compute cost ratio** | Idle compute cost / tổng compute cost | Mức lãng phí compute |
| **Suspended storage cost** | Storage/snapshot cost khi compute suspended | Chi phí giữ dữ liệu |
| **Workspace utilization** | Usage/request hoặc active time/available time theo định nghĩa | Cấp tài nguyên có phù hợp? |
| **Right-sizing opportunity** | Workspace có usage thấp/cao kéo dài so với profile | Profile nào cần điều chỉnh? |
| **Quota rejection rate** | Request hợp lệ bị từ chối vì quota / tổng request hợp lệ | Quota có quá chặt? |
| **Resume latency P50/P95** | Từ resume request tới READY/connectable | Autosuspend có gây chờ? |
| **Time-to-first-productive-task** | Từ mở workspace tới test/build task thành công | Developer bắt đầu làm việc nhanh không? |
| **Cleanup completion rate** | Resource được thu hồi/retain đúng policy / tổng resource cần cleanup | Lifecycle có tin cậy? |
| **Orphaned resource cost** | Chi phí tài nguyên không có owner/lease hợp lệ | Chi phí thất thoát |
| **Budget forecast variance** | Actual hoặc final cost so với forecast | Dự báo có đáng tin? |
| **Developer task completion** | Tác vụ hoàn tất / tác vụ thử trong usability study | Tối ưu chi phí có làm hỏng UX? |
| **Support ticket rate** | Ticket về workspace/chi phí trên developer hoặc workspace | Chính sách có dễ hiểu? |

### 19.1. Ví dụ tính toán KPI

Trong một tháng, một team có 1.000 compute hours, trong đó 250 giờ được phân loại idle trước autosuspend. Compute cost tổng là 200 đơn vị tiền; cost idle được ước lượng theo cùng rate là 50 đơn vị.

~~~text
Idle compute cost ratio = 50 / 200 × 100% = 25%
Active compute cost = 200 - 50 = 150 units
~~~

Đây là ví dụ giả định. Cần thống nhất cách định nghĩa idle và rate card; nếu idle reservation không được billing theo usage, phép phân bổ có thể khác. KPI này không tính storage, dependency hay shared overhead.

### 19.2. Phân nhóm trước khi kết luận

Phân tích theo team, project type, profile, region, local/remote, workspace age, active/suspended, storage class và task category. P50 có thể tốt trong khi P95 resume chậm; average CPU thấp có thể che nhóm monorepo bị throttling. Không dùng số trung bình duy nhất để quyết định giảm tài nguyên.

### 19.3. Không khuyến khích hành vi tối ưu sai

Nếu chỉ chargeback compute hours, team có thể chuyển workload sang CI hoặc shared service mà không giảm tổng chi phí. Nếu thưởng theo ít workspace, developer có thể dùng một workspace khổng lồ luôn chạy. Hãy theo dõi **cost per successful task**, task completion, build/test latency, resource utilization và support cùng lúc.

## 20. Lộ trình triển khai cho platform team

1. **Kiểm kê:** workspace, compute, storage, dependencies, gateway, cache, logs và owner hiện có.
2. **Chuẩn metadata:** workspace ID, team, component, cost center, profile, region, resource IDs và lifecycle events.
3. **Xây profile:** Small/Medium/Large/specialized với sizing dựa trên dữ liệu, quota và support owner.
4. **Định nghĩa lifecycle:** idle, suspend, resume, max lifetime, retention, delete và cleanup verification.
5. **Bổ sung quota/fairness:** per-user/team/project, burst, priority và capacity dashboard.
6. **Kết nối billing:** rate card, billing export, cost allocation và reconciliation.
7. **Cung cấp showback:** developer/team thấy estimate, actual, suspended storage và cost drivers.
8. **Thử nghiệm autosuspend/right-sizing:** pilot theo profile, đo task interruption, resume latency và cost saved.
9. **Thiết lập runbook/budget alert:** owner, ngưỡng, exception và quy trình xử lý.
10. **Mở rộng có kiểm soát:** thêm GPU, region, preview và dependency cost khi attribution/lifecycle đã đủ tin cậy.

### 20.1. MVP có ích

MVP có thể bắt đầu với một profile local/remote, một team pilot, workspace ID/owner/cost center, idle suspend và delete có cleanup verification, quota cơ bản, usage dashboard và showback estimate. Chưa cần chargeback chính thức ngay nếu billing attribution chưa đáng tin.

Mục tiêu đầu tiên là trả lời được: **workspace nào đang chạy, ai sở hữu, tài nguyên nào còn tồn tại, vì sao chưa xóa và chi phí ước lượng/actual là bao nhiêu?**

## 21. Bài tập tình huống: quản lý workspace cho nhóm Commerce

**Bối cảnh:** một tổ chức có 120 developer dùng remote workspace. Dự án gồm frontend TypeScript, Java monorepo và Python data workers. Team Commerce có 40 developer, team Data có 20, Platform có 12; còn lại thuộc các nhóm khác. Mỗi team có cost center riêng. Workspace có compute VM/Pod, persistent volume, gateway, image cache và database sandbox.

Hiện trạng:

- Có 240 workspace record, trong đó 90 workspace không có session trong 24 giờ.
- 35 workspace đã idle nhưng vẫn chạy compute.
- Persistent storage tổng 8 TiB, 30% là cache/artifacts ít được dùng.
- Database sandbox có 18 instance không còn workspace owner.
- Resume P95 là 7 phút vào đầu giờ làm việc.
- Team Data dùng GPU theo đợt, đôi khi giữ accelerator qua cuối tuần.
- Chi phí tháng tăng 28% nhưng billing export chưa gắn được cost center cho 15% resource.

### Yêu cầu

1. **Inventory:** phân biệt workspace records với compute, volumes, DB sandbox, gateway và cache; nêu resource nào có thể tạo chi phí sau suspend.
2. **Lifecycle:** đề xuất idle timeout, max lifetime, retention và cảnh báo trước expiry cho daily, PR và GPU workspace.
3. **Sizing:** xây ba profile CPU/RAM/storage và một profile GPU; nêu cách đo trước khi cấp chính thức.
4. **Quota/fairness:** đề xuất quota per-user/team và cơ chế burst/priority khi đầu giờ có nhiều resume.
5. **Capacity:** giải thích vì sao tổng CPU còn dư nhưng large workspace vẫn pending; đề xuất dữ liệu cần theo dõi.
6. **Cost allocation:** xác định metadata tối thiểu để nối workspace, provider resource và cost center; xử lý 15% chưa phân bổ.
7. **Autosuspend:** thiết kế loại trừ test dài, grace period và quy trình resume; tránh giám sát nội dung terminal.
8. **Storage:** phân loại source chưa push, cache, artifact, DB volume và snapshot; nêu cách cleanup an toàn.
9. **Budget:** đề xuất cảnh báo 70/90/100% và hành động không làm mất task đang chạy.
10. **KPI:** chọn ít nhất ba KPI FinOps và ba KPI Developer Experience; định nghĩa mẫu số.
11. **Runbook:** xử lý 18 DB sandbox mồ côi và trường hợp workspace đã delete nhưng PVC vẫn tồn tại.
12. **Pilot:** chọn một team/profile để thử right-sizing/autosuspend và thiết kế cách so sánh trước/sau.

### Gợi ý hướng giải

Không dùng 90 workspace không có session trong 24 giờ làm kết luận tự động rằng tất cả có thể xóa. Phân biệt idle compute, storage và dependency lease; xác minh task dài và owner. Bắt đầu bằng suspend compute có cảnh báo, giữ volume theo TTL được công bố, sau đó cleanup resource hết hạn theo provider IDs. DB sandbox mồ côi cần kiểm tra consumer/retention trước khi deprovision.

Quota phải phản ánh profile mix và nhu cầu đồng thời. Resume P95 cao có thể do node fragmentation, GPU pool, volume attach hoặc registry cold start; cần phân tích pending reasons thay vì chỉ mua thêm CPU. Cost attribution cần workspace/resource IDs, team/cost center, profile, region và timestamp. Với 15% chưa phân bổ, hiển thị unallocated và làm reconciliation.

Đối với pilot, so sánh cost per productive task, idle compute ratio, resume P95, build/test latency, cleanup completion và support tickets. Không chỉ so hóa đơn tổng vì số lượng task và profile có thể thay đổi giữa hai giai đoạn.

### Tiêu chí đánh giá bài làm

| Tiêu chí | Đạt khi |
|---|---|
| **Lifecycle** | Phân biệt idle, suspend, expiry, delete và retention |
| **Resource sizing** | Dựa trên workload và đo peak/latency, không chọn số tùy tiện |
| **Fairness** | Có quota, queue, priority và burst rõ |
| **FinOps** | Direct/shared cost, owner và unallocated được giải thích |
| **Data safety** | Không xóa source chưa push hoặc resource còn retention |
| **Developer Experience** | Có resume SLO, cảnh báo và remediation |
| **Operations** | Có mapping provider IDs, runbook và cleanup verification |

## 22. Câu hỏi tự kiểm tra

1. Workspace khác session và dependency lease như thế nào?
2. Vì sao xóa Pod không đồng nghĩa mọi chi phí của workspace chấm dứt?
3. Phân biệt idle timeout, maximum lifetime và data retention.
4. Vì sao CPU thấp không đủ để xác định workspace có thể suspend?
5. Request, limit, usage và allocatable khác nhau ra sao trong Kubernetes?
6. Vì sao quota không bảo đảm scheduler luôn có capacity?
7. Node có tổng CPU còn dư nhưng workspace large vẫn pending có thể do nguyên nhân nào?
8. Preemption có thể làm mất dữ liệu hoặc công việc nào?
9. Autosuspend giúp giảm khoản chi phí nào và khoản nào có thể vẫn còn?
10. Resource owner và cost owner có nhất thiết là một không?
11. Showback khác chargeback ở đâu? Vì sao nên bắt đầu bằng showback?
12. Vì sao shared platform overhead cần quy tắc phân bổ được công bố?
13. Budget khác quota và capacity như thế nào?
14. Vì sao budget alert không thay thế runtime quota?
15. Cost per productive workspace-hour cần định nghĩa productive ra sao?
16. Tại sao right-sizing chỉ theo average CPU có thể làm trải nghiệm tệ hơn?
17. Cache prebuild có thể giảm chi phí nào và tạo chi phí/rủi ro nào?
18. Khi workspace suspended, dữ liệu nào có thể vẫn tạo phí?
19. Cần metadata nào để nối billing export với workspace và team?
20. Vì sao resource không có owner nên được hiển thị unallocated thay vì chia đều?
21. Một budget vượt ngưỡng có nên tự động xóa volume không? Giải thích.
22. KPI nào giúp nhận biết autosuspend đang quá aggressive?
23. Làm sao phân biệt capacity shortage với node fragmentation?
24. Tại sao phải đo cost per successful task cùng tổng chi phí?
25. Một workspace đã delete nhưng còn database sandbox cần cleanup theo trình tự nào?

## Thuật ngữ tham khảo

| Thuật ngữ | Nghĩa |
|---|---|
| **TTL** | Thời hạn tối đa hoặc lease lifetime của workspace/resource |
| **Idle timeout** | Khoảng không hoạt động trước khi suspend |
| **Retention** | Thời gian giữ dữ liệu/tài nguyên sau một sự kiện lifecycle |
| **Right-sizing** | Điều chỉnh tài nguyên theo nhu cầu đo được |
| **Quota** | Giới hạn usage hoặc tài nguyên được phép cấp |
| **Fair-share** | Phân bổ capacity theo trọng số/nhu cầu giữa các nhóm |
| **Headroom** | Capacity dự phòng cho peak, rollout và lỗi |
| **Fragmentation** | Tài nguyên còn tổng thể nhưng phân tán khiến request không fit |
| **Showback** | Hiển thị chi phí cho owner để họ hiểu và tối ưu |
| **Chargeback** | Phân bổ chi phí vào budget/cost center theo quy trình |
| **Cost allocation** | Gắn direct/shared costs với owner hoặc đơn vị chịu chi phí |
| **Unit economics** | Chi phí theo một đơn vị kết quả/tác vụ |
| **Orphaned resource** | Tài nguyên còn tồn tại nhưng mất owner/lease hợp lệ |
| **Reconciliation** | Đối chiếu inventory, lifecycle và billing records |

## Kết luận

**Quản lý thời hạn, tài nguyên và chi phí của workspace** đòi hỏi quản lý đồng thời **vòng đời compute, storage, dependency, network và dữ liệu**, cùng quota, capacity, owner và budget. Idle timeout, suspend, TTL và delete phải có ý nghĩa riêng; autoscaling cần xét fairness và fragmentation; cost allocation cần nối được workspace với provider resources và cost center; showback phải minh bạch về nguồn, độ trễ và giả định.

Trong **Internal Developer Platform**, các quy tắc này cần được tích hợp vào **development profile, service catalog, self-service API, portal và hoạt động vận hành**. Developer nên biết profile nào phù hợp, tài nguyên được cấp bao nhiêu, workspace sẽ suspend/expire khi nào và chi phí ước lượng ra sao. Platform team cần chứng minh tối ưu chi phí không làm giảm **time-to-first-task, build/test performance, resume reliability và task completion**. Mục tiêu là dùng tài nguyên hiệu quả, phân bổ minh bạch và giữ môi trường sẵn sàng khi developer cần.

