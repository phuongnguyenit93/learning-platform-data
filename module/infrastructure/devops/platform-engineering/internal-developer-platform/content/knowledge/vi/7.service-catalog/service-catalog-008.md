# Phân biệt catalog với CMDB và nguồn trạng thái vận hành trực tiếp

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vai trò và phạm vi của **software catalog**, **Configuration Management Database (CMDB)** và **hệ thống cung cấp trạng thái vận hành trực tiếp** trong một tổ chức.
2. Phân biệt **thực thể phần mềm logic**, **configuration item (CI)**, **đối tượng triển khai** và **dữ liệu quan sát theo thời gian**; tránh đồng nhất chúng khi tích hợp.
3. Chọn hệ thống có thẩm quyền cho từng loại thông tin như owner, mã nguồn, mức quan trọng nghiệp vụ, trạng thái triển khai, cấu hình và sức khỏe runtime.
4. Thiết kế liên kết giữa catalog, CMDB, CI/CD, GitOps, Kubernetes, cloud inventory và observability có định danh, nguồn gốc, phân quyền và độ mới rõ ràng.
5. Sử dụng đúng nguồn thông tin khi phát triển dịch vụ, xử lý sự cố, đánh giá tác động thay đổi, quản lý tài sản và triển khai qua golden path của Internal Developer Platform (IDP).
6. Đặt các guardrail và chỉ số đo chất lượng dữ liệu, khả năng tìm kiếm và hiệu quả làm việc của developer.

## 1. Vì sao một tổ chức có nhiều nơi chứa thông tin về cùng service?

Giả sử nhóm Checkout vận hành ứng dụng **checkout-api**. Khi muốn thay đổi API, developer cần repository, hợp đồng API và nhóm sở hữu. Khi xử lý sự cố, SRE cần trạng thái workload, logs, traces, metrics và runbook. Khi chuẩn bị một thay đổi ảnh hưởng tới dịch vụ quan trọng, bộ phận quản lý dịch vụ có thể cần mã CI, mức độ quan trọng, các phụ thuộc, người phê duyệt và bản ghi thay đổi.

Các thông tin này thường đến từ nhiều hệ thống:

- **Software catalog** mô tả checkout-api là một Component, thuộc system Commerce, do nhóm Checkout sở hữu, cung cấp API nào, phụ thuộc vào đâu, liên kết tới Git và tài liệu gì.
- **CMDB** quản lý các configuration item (CI) thuộc phạm vi doanh nghiệp và quan hệ liên quan tới dịch vụ, ứng dụng, máy chủ, tài nguyên, nhà cung cấp, quy trình thay đổi hoặc quản lý cấu hình theo mô hình của tổ chức.
- **Hệ thống vận hành** như Kubernetes, GitOps, cloud controller, CI/CD và observability phản ánh cấu hình mong muốn, workload hiện hữu, phiên bản, tình trạng đồng bộ, sức khỏe và số liệu trong từng khoảng thời gian.

Cả ba có thể chứa cùng tên checkout-api, nhưng **câu hỏi mà chúng có trách nhiệm trả lời khác nhau**. Nếu xem chúng là những bảng dữ liệu có thể ghi đè tự do cho nhau, portal dễ cho thấy một thông tin có vẻ nhất quán nhưng thực chất sai ngữ nghĩa.

Trong mô-đun **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, IDP được thiết kế như một **sản phẩm nội bộ** để developer tự tạo service, cấp tài nguyên, triển khai theo golden path, sử dụng service catalog, template, self-service API và guardrail. IDP cần cho người dùng một nơi bắt đầu thuận tiện, đồng thời giữ được nguồn gốc và quyền thực thi của các hệ thống chuyên trách.

## 2. Ba hệ thống: mục đích, đơn vị dữ liệu và nhịp thay đổi

| Khía cạnh | Software catalog | CMDB | Hệ thống trạng thái vận hành trực tiếp |
|---|---|---|---|
| **Câu hỏi chính** | “Có thành phần nào, làm gì, ai sở hữu, học và thao tác ở đâu?” | “Những CI nào cần được quản lý, quan hệ và tác động thay đổi là gì?” | “Đối tượng nào đang chạy, hệ thống đang quan sát điều gì ở thời điểm này?” |
| **Đối tượng phổ biến** | Component, API, Resource, System, Group, Template | Business service, application service, software/hardware CI, cloud resource và quan hệ theo mô hình CMDB | Deployment, Pod, VM, job, GitOps application, image, metric, log, trace, alert |
| **Trọng tâm** | Khám phá, ownership, self-service, thông tin dành cho developer | Kiểm soát cấu hình, quản lý tài sản/quan hệ, thay đổi và quy trình ITSM | Điều khiển và quan sát vận hành, chẩn đoán, đánh giá trạng thái |
| **Nguồn cập nhật** | Descriptor Git, catalog API/provider, tích hợp dữ liệu | Quy trình quản lý cấu hình, discovery, hệ thống tài sản, liên kết ITSM và nguồn tích hợp | Controller, agent, runtime API, CI/CD, telemetry, các lần phát hành |
| **Nhịp thay đổi** | Thường gắn với vòng đời service, ownership và tài liệu | Tùy lớp CI; từ chậm đến liên tục nếu có discovery tự động | Có thể tính theo giây/phút; tùy loại nguồn và độ trễ telemetry |
| **Thao tác điển hình** | Tìm owner, repo, API, template, dashboard và chạy workflow được cấp phép | Xem CI, quan hệ, đánh giá thay đổi, xử lý yêu cầu cấu hình | Truy vấn logs/traces, kiểm tra desired/observed state, deploy hoặc rollback qua controller |
| **Hạn chế nếu dùng riêng** | Có thể không biết sức khỏe runtime hiện tại hoặc đầy đủ dữ liệu tài sản | Có thể chưa mô tả tốt hành trình developer hoặc source code; phụ thuộc phạm vi triển khai | Khó thay thế mô tả nghiệp vụ, trách nhiệm dài hạn và bản đồ toàn tổ chức |

Đây là **sự phân biệt theo vai trò thông thường**, không phải ranh giới tuyệt đối. Một CMDB hiện đại có thể nhận discovery tự động và thông tin gần thời gian thực; một software catalog có thể dùng plugin để hiển thị deployment; một nền tảng observability có thể có service map và owner. Khi các chức năng chồng lấp, cần **quy định nguồn có thẩm quyền theo từng trường và mục đích sử dụng**, không chọn một hệ thống làm “chủ của mọi dữ liệu”.

### 2.1. “Software catalog” và “service catalog” cũng có thể khác nhau

Trong IDP, **software catalog** thường là danh mục các thành phần phần mềm và quan hệ, chẳng hạn checkout-api, checkout-public-api và orders-db.

Trong ITSM, **service catalog** thường mô tả các dịch vụ hoặc yêu cầu có thể cung cấp cho người dùng tổ chức; trong IDP, danh mục khả năng **self-service** có thể gồm template tạo service, cấp database, cấp môi trường hoặc mở yêu cầu quyền.

Vì thế, cùng chữ “catalog” chưa nói đủ về chức năng. Khi thiết kế portal nên phân biệt **thực thể đang tồn tại** và **sản phẩm/quy trình người dùng có thể yêu cầu**.

## 3. Phân biệt bốn lớp đối tượng qua ví dụ Checkout

Một hệ thống có thể được nhìn qua nhiều lớp:

~~~mermaid
flowchart LR
    B["Business service: Đặt hàng"] -->|được hỗ trợ bởi| S["Application service / CI: Checkout"]
    S -->|ánh xạ| C["Catalog Component: checkout-api"]
    C -->|cung cấp| A["API: checkout-public-api"]
    C -->|phụ thuộc logic| R["Resource: orders-db"]
    C -->|được triển khai thành| D["Deployment: checkout-api-prod"]
    D -->|chạy trên| K["Kubernetes / cloud target"]
    D -->|được quan sát bởi| O["Metrics / Logs / Traces"]
~~~

Sơ đồ minh họa một trường hợp có thể xảy ra. Trong thực tế, business service có thể bao gồm nhiều application service; một application service có thể ánh xạ tới nhiều Component, một Component có thể có nhiều deployment và một target có thể chứa nhiều workload. Những cạnh “ánh xạ”, “được hỗ trợ bởi” cần có định nghĩa nội bộ rõ ràng.

| Lớp | Ví dụ | Cần trả lời |
|---|---|---|
| **Năng lực nghiệp vụ** | Dịch vụ Đặt hàng | Hoạt động kinh doanh nào bị ảnh hưởng nếu checkout gặp sự cố? |
| **CI trong CMDB** | Application service Checkout, CI máy chủ hoặc database | Đơn vị nào nằm trong phạm vi quản lý cấu hình và thay đổi? |
| **Thành phần logic trong software catalog** | Component checkout-api, API checkout-public-api | Code và contract ở đâu, ai sở hữu, những quan hệ logic nào tồn tại? |
| **Đối tượng runtime** | Deployment, Pod, Argo CD Application, database instance | Phiên bản nào mong muốn/đang chạy, health có dữ liệu mới không? |

### 3.1. Định danh không phải một-một

Ví dụ checkout-api có một canonical catalog reference nhưng:

- Mã nguồn nằm trong một **monorepo** chứa nhiều service.
- Nó có **hai deployment production theo region** và một deployment staging.
- Cả checkout-api và order-worker có thể được CMDB ánh xạ vào một application service Checkout lớn hơn.
- Cơ sở dữ liệu orders-db là **Resource logic**, còn CMDB có thể quản lý cả database CI, cluster CI hoặc máy chủ nền.

Thiết kế tích hợp phải chấp nhận quan hệ **một-nhiều hoặc nhiều-nhiều** và có quy tắc ánh xạ tương ứng. Không ép “một repo = một Component = một CI = một Deployment = một Pod”.

### 3.2. Không phải mọi object có thể quan sát đều cần thành CI

Một Pod có vòng đời ngắn có thể sinh và biến mất khi autoscaling; không nhất thiết đáng quản lý như một CI độc lập trong CMDB. Tùy chính sách và công cụ, tổ chức có thể quản lý workload, cluster hoặc application service ở độ hạt bền vững hơn rồi để hệ thống runtime cung cấp chi tiết instance.

Ngược lại, tài sản hạ tầng quan trọng có thể cần là CI dù không có source code trong Git và không được phát triển như một Component.

## 4. So sánh theo tình huống sử dụng

| Người dùng/tình huống | Câu hỏi | Điểm vào phù hợp | Nguồn cần mở tiếp |
|---|---|---|---|
| Developer sửa tính năng | “Checkout API ở repo nào, ai review?” | Software catalog | SCM, API docs, pipeline |
| Developer mới | “Service nào xử lý giỏ hàng?” | Software catalog/search | Overview, system graph, docs |
| SRE trực ca | “Checkout đang lỗi tại vùng nào?” | Catalog để điều hướng hoặc portal vận hành | Tracing, metrics, logs, Kubernetes, controller |
| Người phát hành | “Production đang chạy revision nào?” | Trang deployment trong IDP | GitOps/controller hoặc runtime được xác thực |
| Change manager | “Thay đổi database này có ảnh hưởng dịch vụ nghiệp vụ nào?” | CMDB và graph phụ thuộc được kiểm chứng | Catalog, inventory, API registry, telemetry |
| Quản trị tài sản | “Máy chủ/CI nào đang nằm trong diện bảo trì?” | CMDB hoặc asset system | Cloud/infrastructure inventory |
| Platform engineer | “Những service chưa có owner hoặc runbook?” | Catalog quality/scorecard | Directory, docs, CMDB nếu có |
| Developer cấp database | “Tôi được phép tạo database loại nào?” | Danh mục self-service IDP | Provisioning API, policy/quota, IaC |

**Một điểm vào duy nhất không có nghĩa một nơi tự nắm dữ liệu chính xác nhất cho mọi việc.** IDP có thể đưa người dùng tới đúng công cụ bằng liên kết hoặc plugin, đồng thời hiển thị nguồn và thời điểm của dữ liệu mà nó tổng hợp.

## 5. Các khái niệm cần giữ riêng khi tích hợp

### 5.1. Declared, desired, observed và recorded

- **Declared:** thông tin chủ đích do owner khai báo, ví dụ checkout-api thuộc system Commerce, cung cấp API checkout và phụ thuộc resource orders-db.
- **Desired:** trạng thái mà hệ thống điều khiển muốn đạt, ví dụ GitOps mong muốn image digest A ở production.
- **Observed:** trạng thái do controller/agent nhìn thấy tại thời điểm quan sát, ví dụ replica available hoặc image digest B.
- **Recorded:** bản ghi về một sự kiện/quy trình, ví dụ CI/CD ghi nhận deploy job thành công hoặc CMDB ghi lịch sử một thay đổi đã được duyệt.

Chúng có giá trị khác nhau. **Deploy job thành công chưa chứng minh workload hiện đang Healthy.** **Git HEAD mới nhất chưa chứng minh production đã deploy commit đó.** **Một CI được đăng ký trong CMDB chưa chứng minh asset hiện đang chạy.**

### 5.2. Vòng đời khác sức khỏe runtime

| Trường | Giá trị ví dụ | Nghĩa |
|---|---|---|
| Catalog lifecycle | production, experimental, deprecated | Giai đoạn quản lý thành phần |
| CMDB CI lifecycle | planned, in-use, retired theo mô hình tổ chức | Giai đoạn quản lý CI/tài sản |
| Deployment environment | dev, staging, production | Ngữ cảnh triển khai |
| GitOps sync | Synced, OutOfSync, Unknown | Sự đồng bộ giữa desired và observed theo controller |
| Runtime health | Healthy, Degraded, Unhealthy, Unknown | Trạng thái được công cụ đo tại thời điểm cụ thể |
| Incident state | Open, Mitigated, Resolved | Vòng đời xử lý sự cố |

Những tập giá trị trên **chỉ minh họa**, một số hệ thống dùng enum khác nhau. Không lập một field chung tên “status” cho mọi lớp rồi hiển thị như thể chúng có cùng ý nghĩa.

### 5.3. Quan hệ khác nhau dù cùng hiển thị bằng đường nối

Quan hệ **Component dependsOn Resource** là phụ thuộc phần mềm logic. Quan hệ **Business Service supportedBy Application Service** nói về tác động nghiệp vụ. Quan hệ **Deployment runsOn Cluster** nói về vị trí vận hành. Quan hệ **CI connectedTo CI** trong CMDB có thể có ngữ nghĩa tùy class hoặc mô hình quản lý cấu hình.

Khi liên kết graph, **phải giữ tên loại, chiều và nguồn của cạnh**. Không chuyển mọi cạnh thành dependsOn; nếu làm vậy, một truy vấn blast radius có thể trả kết quả sai nghiêm trọng.

## 6. Nguồn có thẩm quyền theo trường dữ liệu

Tích hợp bền vững bắt đầu bằng **data ownership matrix**: trường nào ai chịu trách nhiệm, công cụ nào được quyền cập nhật, nơi nào chỉ đọc hoặc dẫn liên kết.

| Thông tin | Nguồn có thẩm quyền có thể chọn | Hiển thị ở catalog | Kiểm tra bổ sung |
|---|---|---|---|
| Component name và mô tả | Descriptor có owner review trong Git | Bản ghi/field được index | Repo và schema validation |
| Repository URL, default branch | SCM provider | Link tới mã nguồn | Repo ID, rename/redirect |
| Owner của Component | Quy trình service ownership + descriptor | Group reference | Directory xác minh group active |
| Group name/membership | Identity provider/directory | Group entity hoặc liên kết | Quyền xem dữ liệu cá nhân |
| Business service, service tier | CMDB/ITSM nếu tổ chức quy định | Tham chiếu và một số field tóm tắt | Phê duyệt của chủ sở hữu nghiệp vụ |
| CI ID, CI class, tài sản quản lý | CMDB/asset system | CI reference hoặc link | Mapping có xác minh |
| API contract | OpenAPI/AsyncAPI/API registry | API entity và link | Version/compatibility |
| Tài nguyên khai báo | IaC/provisioning | Resource relation hoặc link | Inventory đối chiếu |
| Desired deployment revision | GitOps/deployment definition | Desired state + source | Controller/application ID |
| Observed revision/replicas | Deployment controller/runtime | Observed state + timestamp | Target/namespace mapping |
| Metrics, errors, latency | Observability | Tóm tắt có nguồn hoặc link | Khoảng thời gian, sampling, SLO |
| On-call hiện tại | Incident/on-call system | Đầu mối trực ca có thời điểm | Đừng đồng nhất với service owner |
| Change/incident record | ITSM hoặc incident platform | Liên kết tới record | Quyền người xem |

Ví dụ, CMDB có thể là nguồn chuẩn cho **business criticality** của một service. Catalog có thể hiển thị tier này, nhưng service owner chưa chắc có quyền tự thay đổi business criticality chỉ bằng PR sửa descriptor. Ngược lại, mô tả kỹ thuật và API contract của Component có thể được duy trì tốt nhất trong repository, không nhất thiết phải viết lại trong CMDB.

### 6.1. Đối chiếu nguồn khi hai hệ thống khác nhau

Giả sử CMDB ghi owner của application service Checkout là **commerce-operations**, còn software catalog ghi owner Component checkout-api là **checkout-team**. Đây có thể là khác biệt hoàn toàn hợp lý:

- Nhóm commerce-operations chịu trách nhiệm tổng thể cho application service và quản lý thay đổi nghiệp vụ.
- Nhóm checkout-team sở hữu mã nguồn và khả năng vận hành kỹ thuật của checkout-api.

Phải kiểm tra **owner của đối tượng nào, theo định nghĩa trách nhiệm nào**, trước khi coi đó là xung đột. Nếu hai bản ghi thực sự nói về cùng loại quyền sở hữu và khác giá trị, cần nguồn có thẩm quyền, bằng chứng và quy trình xác minh.

### 6.2. Dữ liệu không có trong một nguồn không có nghĩa không tồn tại

Trường hợp CMDB không có CI cho checkout-api, điều đó có thể do phạm vi CMDB chỉ quản lý application service cấp cao. Khi catalog không thấy Pod, có thể do tích hợp chưa có quyền xem cluster. Khi tracing không có lời gọi API, có thể do sampling hoặc traffic chưa xảy ra trong khoảng đo.

Hãy hiển thị **not mapped, unavailable, not observed, unknown** theo nghĩa chính xác. Đừng biến thiếu dữ liệu thành kết luận rằng đối tượng đã biến mất.

## 7. Thiết kế liên kết giữa catalog và CMDB

Có ba cách thường được cân nhắc:

1. **Link/federated navigation:** catalog giữ CI reference cùng link tới bản ghi CMDB, lấy một số field theo yêu cầu. Dễ triển khai và giữ quyền sở hữu ở hệ thống gốc.
2. **Đồng bộ chọn lọc:** một provider nhập một phần CI/quan hệ có ích để tìm kiếm hoặc tạo graph. Cần mapping canonical ID, version và chính sách chống trùng.
3. **Mô hình hợp nhất có kiểm soát:** một lớp dữ liệu chung kết nối Component, CI, business service, deployment và resource; phù hợp phân tích ảnh hưởng phức tạp nhưng tốn chi phí quản trị schema, vận hành và bảo mật.

Không nên đồng bộ hai chiều tự do, vì một field được sửa ở hai hệ thống có thể tạo **vòng cập nhật** và ghi đè dữ liệu. Cần chỉ rõ hướng dữ liệu theo field, quy tắc conflict và đường sửa tại nguồn chuẩn.

### 7.1. Bảng ánh xạ tham chiếu

| Canonical catalog ref | External system | External ID | Kiểu ánh xạ |
|---|---|---|---|
| component:default/checkout-api | SCM | repository-415 + services/checkout | Mã nguồn của component |
| component:default/checkout-api | CMDB | ci-application-883 | Thành phần góp vào application service/CI |
| component:default/checkout-api | GitOps | app:prod-region-a/checkout | Triển khai production vùng A |
| component:default/checkout-api | GitOps | app:prod-region-b/checkout | Triển khai production vùng B |
| resource:default/orders-db | CMDB | ci-database-271 | Tài nguyên logic ánh xạ CI database |

Các ID chỉ là **dữ liệu giả định**. Bảng này không nhất thiết có quan hệ một-một. Cần lưu **namespace/provider/tenant** của external ID để tránh các hệ thống khác nhau vô tình dùng cùng mã.

### 7.2. Ngữ nghĩa của mapping quan trọng hơn việc khớp tên

Nếu một CMDB CI đại diện cho cả ứng dụng Checkout gồm checkout-api và pricing-worker, không nên tự động gộp hai Component vì chúng cùng trỏ một CI. Đây là **quan hệ nhiều Component góp vào một application service**, không phải bằng chứng hai Component giống nhau.

Khi một repo đổi tên, Component catalog vẫn có thể giữ nguyên ref. Khi application service CMDB đổi mã CI theo migration, cần cập nhật mapping và giữ audit/alias nếu có. Quy trình này phải xử lý tham chiếu đến/đi và không làm mất khả năng tra cứu lịch sử.

### 7.3. Chọn độ hạt có ích

CMDB đôi khi quản lý CI cấp dịch vụ và cả hạ tầng như cluster, VM, database; catalog thường ưu tiên Component, API, Resource có owner và vai trò phát triển. Một nguyên tắc chọn:

> Mô hình hóa thực thể khi tổ chức cần tìm, liên hệ owner, áp chính sách, phân tích tác động hoặc quản lý vòng đời của nó một cách riêng biệt.

Không nhân bản mọi Pod hoặc mọi log event thành catalog entity. Nếu cần thông tin runtime ở độ hạt rất nhỏ, portal nên truy vấn công cụ chuyên trách.

## 8. Thiết kế liên kết với nguồn trạng thái vận hành trực tiếp

### 8.1. Nguồn trạng thái không phải một công cụ duy nhất

- **GitOps controller** có thể cung cấp desired revision, sync status và health theo định nghĩa của controller.
- **Kubernetes** cung cấp workload, replicas, conditions và thông tin instance theo API server.
- **CI/CD** ghi nhận lần build, kiểm thử, deploy job và release.
- **Cloud service API** phản ánh trạng thái tài nguyên do nhà cung cấp quản lý.
- **Observability** cung cấp metrics, logs, traces, SLO và cảnh báo theo khoảng thời gian.
- **Incident platform** ghi diễn biến sự cố và các bước phản ứng của đội vận hành.

Những nguồn trên có thể trả thông tin không đồng nhất vì **đo những sự kiện/thuộc tính khác nhau**, không nhất thiết vì có lỗi đồng bộ. Ví dụ GitOps báo Synced nhưng tỷ lệ lỗi HTTP tăng; điều đó cho biết trạng thái triển khai đồng bộ với cấu hình mong muốn, chứ không khẳng định người dùng cuối không gặp lỗi.

### 8.2. Phân biệt trạng thái snapshot và dữ liệu trực tiếp

Một portal có thể hiển thị bản ghi cuối cùng từ cache, được cập nhật theo poll hoặc sự kiện. Dữ liệu đó **không còn là “live” tuyệt đối** sau khi được sao chép. Cần thể hiện:

- **observedAt:** trạng thái do nguồn quan sát lúc nào.
- **syncedAt:** bản ghi tới catalog lúc nào.
- **source:** controller/cluster/datasource nào đã ghi.
- **target:** environment, cluster, namespace, application ID hoặc region nào.
- **quality:** kết quả còn trong ngưỡng mới, đang stale hay không biết.

Đối với sự cố đang diễn ra, nên đưa đường dẫn tới trang **runtime trực tiếp** hoặc truy vấn nguồn khi người dùng có quyền và cần mức chi tiết cao.

### 8.3. Mô hình bảng hiển thị Deployment

| Environment | Target | Desired revision | Observed revision | Sync | Health | Lần quan sát |
|---|---|---|---|---|---|---|
| staging | cluster-stg/commerce | a1b2c3 | a1b2c3 | Synced | Healthy | 08:00 UTC |
| production | prod-a/commerce | a1b2c3 | 9f8e7d | OutOfSync | Healthy | 08:00 UTC |
| production | prod-b/commerce | a1b2c3 | unknown | Unknown | Unknown | 06:00 UTC |

**Bảng chỉ minh họa một snapshot**, không mô tả tình trạng đang chạy tại thời điểm người học mở bài. Khi dữ liệu đã quá hạn, portal phải đánh dấu Stale/Unknown theo chính sách, kể cả khi bản ghi cuối từng là Healthy. Không gộp production thành một trạng thái “OK” nếu nhiều region có health hoặc revision khác nhau.

### 8.4. “Observed” có giới hạn bằng chứng

Tracing có thể bị sampling, logs có thể chậm ingest, metrics được tổng hợp theo khoảng thời gian, health check chỉ kiểm tra một phần hành vi. Một service có Pod Ready vẫn có thể trả lỗi cho người dùng do phụ thuộc downstream hoặc dữ liệu lỗi.

Vì vậy catalog nên hỗ trợ **triangulation**: liên kết desired/observed revision, health, golden signals, traces, logs và incident context. Không dùng một tín hiệu đơn lẻ làm khẳng định tổng quát về mọi khía cạnh trạng thái dịch vụ.

## 9. Kiến trúc tích hợp: “điểm vào thống nhất, nguồn dữ liệu rõ ràng”

Một mẫu kiến trúc:

~~~mermaid
flowchart LR
    G["Git / API specs / Group directory"] --> I["Catalog ingestion & normalization"]
    M["CMDB / ITSM CI relationships"] --> MAP["Verified mapping & selected fields"]
    I --> C["Software catalog entities & graph"]
    MAP --> C
    C --> S["Search / Portal / Self-service"]
    D["CI/CD / GitOps / Cloud / Kubernetes"] --> A["Deployment integration"]
    O["Metrics / Logs / Traces / On-call"] --> A
    A --> S
    S -->|Mở nguồn có thẩm quyền| M
    S -->|Mở trạng thái trực tiếp| D
    S -->|Mở điều tra| O
~~~

Các mũi tên minh họa **luồng dữ liệu/điều hướng**, không phải yêu cầu mọi công cụ phải gọi trực tiếp qua catalog. Một số thông tin được lưu có kiểm soát; một số được lấy theo nhu cầu; một số chỉ là liên kết. Thiết kế thực tế phải cân nhắc latency, tải nguồn, phân quyền, API quota và chính sách lưu trữ.

### 9.1. Tách ba loại dữ liệu

**Thông tin tương đối ổn định:** canonical ID, owner, system, description, repo. Có thể đồng bộ và index để tìm kiếm, truy cập khi nguồn bị gián đoạn với cảnh báo phù hợp.

**Quan hệ/CI có yêu cầu quản trị:** business criticality, application service mapping, policy, CI class. Đồng bộ chọn lọc hoặc liên kết tới CMDB; cần nguồn chuẩn và review.

**Thông tin động:** deployment status, incident hiện hành, latency, error rate, replicas. Cần timestamp và ngưỡng freshness; có thể lấy on-demand để tránh cache đánh lừa người dùng.

### 9.2. Read-through và đồng bộ định kỳ

| Phương án | Phù hợp | Điểm cần kiểm soát |
|---|---|---|
| **Link trực tiếp** | Nguồn chuyên sâu, dữ liệu nhạy cảm hoặc tần suất thấp | Quyền truy cập, link còn đúng, người dùng có thể chuyển ứng dụng |
| **Cached snapshot** | Danh mục, tìm kiếm, trang tổng quan, phân tích có tolerance trễ | Provenance, lastSyncedAt, chính sách stale, refresh |
| **Query-on-demand** | Health/revision cần mức mới cao, ít truy cập hoặc chi phí cache lớn | Timeout, rate limit, quyền tại nguồn, graceful degradation |
| **Event + reconcile** | Git changes, CI/CD events, CMDB updates, discovery | Idempotency, events mất/trùng/đến trễ, full snapshot kiểm tra |

Một portal có thể kết hợp các phương án. Ví dụ: mô tả và owner lấy từ catalog cache; business criticality từ CMDB đã đồng bộ; bảng deployment từ plugin query GitOps với timestamp; log/traces mở tại observability tool.

## 10. Ví dụ biểu diễn Component trong software catalog

Đoạn dưới sử dụng mô hình entity kiểu **Backstage**. Những URL và tên nhóm là giả định; cần cấu hình ingestion/plugin phù hợp trước khi có thể sử dụng.

~~~yaml
# catalog-info.yaml - ví dụ Component logic
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: checkout-api
  title: Checkout API
  description: Tiếp nhận giỏ hàng, xác thực và tạo đơn đặt hàng
  tags:
    - checkout
    - commerce
  annotations:
    github.com/project-slug: example-org/commerce-services
    example.org/cmdb-ci-id: ci-application-883
  links:
    - url: https://example.org/docs/checkout-api
      title: Tài liệu checkout-api
    - url: https://example.org/runbooks/checkout-api
      title: Runbook
    - url: https://example.org/cmdb/ci-application-883
      title: Bản ghi CMDB liên quan
    - url: https://example.org/deployments/checkout-api
      title: Trang triển khai trực tiếp
spec:
  type: service
  lifecycle: production
  owner: group:default/checkout-team
  system: commerce
  providesApis:
    - checkout-public-api
  dependsOn:
    - component:default/pricing-api
    - resource:default/orders-db
~~~

**Giải thích:**

- **Component checkout-api** là thực thể phần mềm logic. Nó không tương đương một CI riêng lẻ hoặc một Deployment.
- **spec.owner** chỉ tới Group; cần directory và quy trình xác nhận ownership để bảo đảm group có thật và đã nhận trách nhiệm.
- **github.com/project-slug** là annotation thường dùng cho các tích hợp GitHub, còn **example.org/cmdb-ci-id** là **annotation tùy chỉnh minh họa**, không phải tên được Backstage/CMDB hỗ trợ sẵn.
- **metadata.links** dẫn tới CMDB và runtime. Link không tự đồng bộ CI hay xác minh tình trạng triển khai.
- **spec.lifecycle: production** thể hiện giai đoạn của Component, không chứng minh production hiện Healthy.
- Các ref đến API và Resource là quan hệ khai báo; entity đích phải tồn tại hoặc được provider tạo, và cần kiểm tra nguồn dữ liệu.

### 10.1. Ví dụ hợp đồng ánh xạ CMDB

Nếu cần một service tích hợp nội bộ, có thể xây một record ánh xạ như:

~~~json
{
  "catalogRef": "component:default/checkout-api",
  "cmdbLink": {
    "sourceSystem": "enterprise-cmdb",
    "tenant": "internal",
    "ciId": "ci-application-883",
    "ciClass": "application-service",
    "relationshipType": "contributes-to"
  },
  "verifiedBy": "group:default/platform-integration",
  "verifiedAt": "2026-12-01T08:00:00Z",
  "lastSyncedAt": "2026-12-01T08:05:00Z"
}
~~~

**Đây là JSON minh họa do platform team tự định nghĩa**, không phải hợp đồng chuẩn của một CMDB, Backstage hay API có sẵn. Nên lưu ngoại khóa gồm provider/tenant/CI ID, kiểu quan hệ và nguồn xác minh. Nếu CI class đổi, logic mapping phải kiểm tra trước khi giữ nguyên nghĩa liên kết.

### 10.2. Ví dụ hợp đồng trạng thái runtime

~~~json
{
  "catalogRef": "component:default/checkout-api",
  "runtimeObservations": [
    {
      "environment": "production",
      "target": "prod-region-a/commerce",
      "controller": "gitops-controller",
      "applicationId": "checkout-api-prod-a",
      "desiredRevision": "commit-a1b2c3",
      "observedRevision": "commit-9f8e7d",
      "syncStatus": "OutOfSync",
      "healthStatus": "Healthy",
      "observedAt": "2026-12-01T08:00:00Z",
      "syncedAt": "2026-12-01T08:00:20Z",
      "sourceUrl": "https://example.org/deployments/prod-a/checkout-api"
    }
  ]
}
~~~

Hợp đồng cũng chỉ là **ví dụ tùy biến**, không phải API mặc định. Trạng thái là snapshot thuộc **production vùng A**, không thể suy ra trạng thái toàn bộ production hoặc trạng thái tại một thời điểm sau đó. UI cần hiển thị dấu thời gian và áp chính sách stale.

## 11. Một ca sự cố: đối chiếu ba nguồn để ra quyết định

**Tình huống:** SRE được báo tỷ lệ lỗi của checkout tăng lúc 10:15 UTC. Portal cho thấy trang checkout-api có owner Checkout Team, CMDB ghi application service Checkout thuộc nhóm Commerce Operations, bảng deployment từ lần đồng bộ 09:55 UTC báo Healthy.

### Bước 1. Tìm đúng thành phần trong catalog

Tìm theo “đặt hàng” hoặc checkout-api để mở **canonical Component ref**, kiểm tra mô tả, runbook, owner và quan hệ với pricing-api, orders-db. Catalog giúp xác định đúng hệ thống và các đầu mối kỹ thuật.

### Bước 2. Mở trạng thái runtime có thời điểm hiện hành

Bản ghi Healthy lúc 09:55 UTC không đủ làm bằng chứng cho sự cố 10:15 UTC. SRE mở deployment controller, metrics, logs/traces và alert:

- So sánh desired revision, observed revision, rollout, replicas.
- Xem error rate, latency, traffic, saturation theo **đúng vùng và khoảng thời gian**.
- Xác minh dependency được khai báo và được quan sát ở thời điểm liên quan.
- Dùng dữ liệu runtime để quyết định cần điều tra pricing, database, deploy hay một nguyên nhân khác.

### Bước 3. Tra CMDB khi cần đánh giá phạm vi nghiệp vụ

Qua liên kết CI đã xác minh, người trực xem application service Checkout hỗ trợ business service nào, phụ thuộc quản trị nào và ai cần được thông báo theo quy trình incident/change. Thông tin business impact có thể bổ sung cho graph software, nhưng không thay thế metrics để xác định tình trạng hiện hành.

### Bước 4. Thực hiện và ghi nhận hành động đúng nơi

Nếu cần rollback, người có quyền thao tác qua CI/CD/GitOps hoặc cơ chế triển khai được tổ chức phê duyệt. Khi cần mở incident/change record, dùng hệ thống ITSM hoặc incident platform. Catalog là **điểm điều hướng và ngữ cảnh**; chính sách hành động và audit phải được thực thi trong hệ thống có thẩm quyền.

**Kết quả mong muốn:** một người dùng biết mở đúng nguồn đúng lúc, không lấy bản ghi cũ trong catalog hay CMDB làm bằng chứng trực tiếp cho sức khỏe runtime.

## 12. Một ca thay đổi: đánh giá tác động trước khi sửa tài nguyên

**Tình huống:** nhóm cơ sở dữ liệu muốn nâng cấp orders-db ở production. Thay đổi có thể ảnh hưởng checkout-api và các thành phần khác.

Một quy trình phối hợp:

1. **CMDB/ITSM:** xác định database CI, mức quan trọng, business service liên quan, lịch bảo trì và quy trình quản lý thay đổi áp dụng.
2. **Software catalog:** tìm các Component khai báo dependsOn orders-db, API do các Component cung cấp, owner và tài liệu tương thích.
3. **Inventory và telemetry:** xác minh những workload **thực sự đang truy cập** database ở environment cần thay đổi; nhận biết dependency không được khai báo hoặc luồng batch hiếm xuất hiện.
4. **Owner review:** các nhóm có liên quan xác nhận mức ảnh hưởng, phương án migration, backup/rollback và test cần thiết.
5. **Thực thi:** thao tác qua công cụ database/automation có policy, quan sát hệ thống sau thay đổi.
6. **Đồng bộ:** cập nhật CI record nếu cần, chỉnh catalog resource/dependency khi kiến trúc đổi, và ghi kết quả vận hành.

Catalog cho biết **ứng viên phụ thuộc theo thiết kế**. CMDB cung cấp **ngữ cảnh quản lý cấu hình và nghiệp vụ**. Runtime giúp kiểm chứng **tình trạng và mức sử dụng thực tế**. Không nguồn nào đủ cơ sở duy nhất để kết luận an toàn tuyệt đối.

### Rủi ro của việc hợp nhất graph không đúng

Nếu CMDB ghi **Application Service Checkout → Database CI**, còn catalog ghi **Component checkout-api → Resource orders-db**, hệ thống không nên tự động quy đổi mọi quan hệ application-service thành dependsOn runtime. Một quan hệ phục vụ quản lý thay đổi có thể rộng hơn việc gọi database trực tiếp. Cần giữ **chiều, loại, nguồn, phạm vi môi trường và trạng thái xác minh** của từng cạnh.

## 13. Chính sách độ mới: khi nào thông tin đủ tin cậy để xem hoặc hành động?

Không nên đặt một hạn sử dụng chung cho mọi dữ liệu.

| Dữ liệu | Đặc tính | Ví dụ quy tắc sử dụng |
|---|---|---|
| Component description | Ít thay đổi nhưng cần đúng ngữ nghĩa | Owner review khi thay đổi chức năng và định kỳ |
| Owner group active | Phụ thuộc thay đổi tổ chức | Đồng bộ directory; cảnh báo ref không còn hiệu lực |
| Business criticality/CI mapping | Quản trị bởi quy trình CMDB/ITSM | Đồng bộ theo SLA dữ liệu; đối chiếu khi đánh giá thay đổi |
| Repository link | Chịu rename, transfer hoặc thay đổi quyền | SCM sync và link check |
| Dependency khai báo | Có thể thiếu khi kiến trúc đổi | Review cùng PR/ADR, đối chiếu IaC/telemetry |
| Desired/observed revision | Có thể thay đổi theo lần deploy | Hiển thị controller source, timestamp và môi trường |
| Runtime health/metrics | Biến động nhanh | Chỉ sử dụng trong khoảng độ mới phù hợp, nếu stale hiển thị Unknown |
| Incident/change status | Thay đổi theo workflow | Liên kết nguồn ITSM/incident; hiển thị thời điểm gần nhất |

Giả sử chính sách runtime quy định nguồn health phải được cập nhật trong 5 phút. Một record có **observedAt cách thời điểm hiện tại 30 phút** cần được gắn **STALE** và không được trình bày như xác nhận Healthy hiện tại, dù giá trị cuối là Healthy.

~~~text
age = now - observedAt
if dataSourceUnavailable:
    display = "Unknown — nguồn không truy cập được"
else if age > freshnessLimit:
    display = "Stale — lần quan sát cuối: observedAt"
else:
    display = "Trạng thái nguồn báo tại observedAt"
~~~

Đây là pseudocode khái niệm; triển khai thật cần xét timezone, clock skew, lỗi ingest, loại status và nhịp controller. Không tự gán Unhealthy chỉ vì connector mất kết nối: **stale là thiếu dữ liệu hiện hành, không phải bằng chứng hệ thống đang lỗi**.

### 13.1. Độ mới khác độ đúng

CMDB có thể được đồng bộ mỗi phút nhưng CI mapping vẫn sai nếu nguồn gốc bị gán nhầm. Tài liệu kiến trúc có thể lâu không chỉnh sửa nhưng vẫn được owner xác minh là đúng. Vì vậy cần tách:

- **sourceUpdatedAt / revision:** nguồn thay đổi lúc nào.
- **syncedAt:** bản sao được cập nhật lúc nào.
- **observedAt:** nguồn quan sát runtime lúc nào.
- **verifiedAt:** người/quy trình xác nhận đúng lúc nào.

Không dùng một trường updatedAt chung để thay thế các ý nghĩa này.

### 13.2. Khi nguồn không sẵn sàng

Ví dụ một đợt quét CMDB trả thiếu một phần CI vì lỗi phân trang, hoặc một connector cloud bị thu hồi quyền. Không nên coi các CI/workload không xuất hiện là đã bị xóa:

1. Ghi lỗi nguồn, phạm vi quét và thời điểm snapshot thành công cuối.
2. Giữ những thông tin hiện có khi phù hợp, nhưng hiển thị nguồn đang stale.
3. Retry an toàn có backoff, kiểm tra credential/quota/pagination.
4. Chỉ thực hiện quy trình retire khi nguồn xác nhận xóa, snapshot hoàn chỉnh và có kiểm tra phụ thuộc.
5. Đưa xung đột mapping vào hàng đợi xác minh, đặc biệt với CI production.

## 14. Bảo mật, phân quyền và ranh giới thực thi

Khi portal nối catalog, CMDB và runtime, quyền truy cập từ các hệ thống **không tự động tương đương nhau**.

### 14.1. Dữ liệu nào cần hạn chế?

- **Catalog:** tên service, owner, API và đường dẫn tài liệu có thể bộc lộ kiến trúc nội bộ.
- **CMDB:** tài sản, network topology, thông tin nhà cung cấp, mức quan trọng, quan hệ nghiệp vụ và hồ sơ thay đổi.
- **Runtime:** cluster, namespace, endpoint, các đường dẫn tới logs/traces có thể chứa dữ liệu nhạy cảm.
- **Directory:** danh sách thành viên, email, thông tin tài khoản và vai trò của người dùng.

Nên phân loại dữ liệu trước khi ingest, chỉ đồng bộ những trường cần thiết và áp quyền **ở API/backend, truy vấn search, graph, facet counts và plugin**, không chỉ ở giao diện. Không đưa token, secret, private key hoặc connection string vào catalog descriptor hay bản ghi ánh xạ.

### 14.2. Có quyền xem chưa chắc có quyền thay đổi

Người dùng có thể xem trang Resource orders-db mà không có quyền sửa database. Họ có thể thấy GitOps deployment nhưng không được rollback. Người có quyền xem CI cũng có thể không có quyền sửa CI hoặc phê duyệt thay đổi.

Từng hệ thống thực thi phải áp dụng IAM/RBAC/ABAC hoặc quy trình phê duyệt thích hợp. Một nút “Deploy” trong IDP chỉ là điểm vào; **backend của workflow và controller phải kiểm tra ủy quyền** ở thời điểm thao tác.

### 14.3. Tích hợp không được tạo vòng ghi dữ liệu

Đồng bộ hai chiều mà không có field ownership có thể gây lỗi: catalog nhận business criticality từ CMDB; sau đó gửi lại cùng trường và vô tình ghi đè một thay đổi mới của CMDB. Hướng xử lý:

- Công bố **owner theo field** và hướng cập nhật một chiều khi có thể.
- Dùng revision/ETag hoặc cơ chế versioning của nguồn để tránh ghi đè thay đổi mới.
- Lưu audit về nguồn, người hoặc service account thay đổi và kết quả.
- Xung đột dữ liệu quan trọng phải có người hoặc quy trình review.
- Phân biệt bản ghi **read-only projection** với dữ liệu do IDP thực sự sở hữu.

## 15. Vận hành tích hợp như một sản phẩm nội bộ

Platform team cần chịu trách nhiệm trải nghiệm của developer, trong khi các domain owner tiếp tục chịu trách nhiệm dữ liệu chuyên môn của mình.

| Vai trò | Trách nhiệm |
|---|---|
| **Platform team** | Tích hợp nguồn, canonical mapping, search, portal, telemetry và cách báo lỗi dữ liệu |
| **Service owner** | Mô tả Component, API, tài liệu, dependency thiết kế và xác nhận ownership |
| **CMDB/ITSM owner** | Mô hình CI, quy trình thay đổi, business service và dữ liệu có thẩm quyền của CMDB |
| **SRE/operations** | Runtime observability, deployment mapping, incident/runbook, feedback về trạng thái |
| **Identity/security** | Group identity, quyền truy cập, phân loại thông tin và chính sách bảo mật |
| **Developer** | Sử dụng, phát hiện lỗi và đề xuất sửa metadata qua luồng được phép |

### 15.1. Hợp đồng hoạt động của connector

Mỗi integration nên có:

1. **Scope:** tenant, organization, cluster, CI class và trường nào được đọc.
2. **Identity map:** cách liên kết external ID với catalog ref, quy tắc tránh trùng và đổi tên.
3. **Refresh contract:** webhook, polling, on-demand và nhịp làm mới.
4. **Freshness contract:** dữ liệu bao lâu thì stale, hành vi UI khi lỗi nguồn.
5. **Failure contract:** retry/backoff, rate limit, timeout, quarantine và cảnh báo.
6. **Security contract:** credential, quyền theo người gọi, chính sách lưu trữ và audit.
7. **Ownership contract:** ai sửa dữ liệu ở nguồn nào và ai xử lý conflict.

Nếu bỏ qua các hợp đồng này, một tích hợp ban đầu dễ hoạt động trong demo nhưng khó tin cậy khi có repo rename, group reorganization, chuyển cluster hoặc outage từ nhà cung cấp.

### 15.2. Lộ trình triển khai hợp lý

1. **Chọn các tác vụ cần hỗ trợ:** tìm service/owner, xem CI liên quan, kiểm tra deployment production và phân tích tác động thay đổi.
2. **Định nghĩa canonical entity và CI mapping:** thử với một system có owner xác nhận; không giả định một-một.
3. **Chọn nguồn chuẩn theo từng field:** SCM, directory, CMDB/ITSM và runtime/controller.
4. **Triển khai điểm vào catalog:** mô tả, owner, repo, docs và link CMDB/runtime phù hợp quyền.
5. **Bổ sung đồng bộ có chọn lọc:** business criticality, CI mapping và metadata cần để filter/impact analysis; hiển thị provenance.
6. **Kết nối trạng thái động theo nhu cầu:** bảng deployment có environment, target, desired/observed revision, timestamp và link tới runtime.
7. **Gắn guardrail trong golden path:** service mới đăng ký Component, owner, repo và mapping nguồn sau provisioning; kiểm tra quyền backend.
8. **Đưa vào vận hành:** cảnh báo stale/invalid mapping, owner issue, link hỏng và lỗi phân quyền; có luồng report/correction.
9. **Đo task success và cải tiến:** xác minh developer/SRE có tìm được đúng nơi, tránh tăng số field mà không tăng giá trị.

## 16. Đo hiệu quả và độ tin cậy

Đo riêng **chất lượng liên kết dữ liệu** và **trải nghiệm hoàn thành công việc**.

| Chỉ số | Cách đo đề xuất | Ý nghĩa |
|---|---|---|
| **Catalog-to-CMDB mapping coverage** | Component thuộc phạm vi cần mapping có CI reference đã xác minh / tổng Component cần mapping | Đã nối đúng hệ thống ở mức cần thiết chưa? |
| **Mapping accuracy** | Mapping đúng theo owner review / số mapping được kiểm tra | Có đang gắn nhầm Component với CI không? |
| **Owner resolution rate** | Component có Group hợp lệ và được xác nhận / tổng Component cần owner | Có thể tìm đúng đầu mối kỹ thuật? |
| **Runtime mapping coverage** | Workload được map về đúng Component / tổng workload thuộc inventory độc lập | Có thể đi từ catalog tới deployment đúng? |
| **Freshness by source** | Bản ghi thuộc phạm vi còn mới theo policy / tổng bản ghi kiểm tra | Dữ liệu có đủ mới cho mục đích dùng? |
| **Broken link/reference rate** | URL/ref lỗi / tổng link/ref đã kiểm tra | Điều hướng có đáng tin không? |
| **Conflict backlog** | Số mapping/field xung đột chưa được xác minh, theo độ tuổi | Có nợ chất lượng dữ liệu? |
| **Time to find owner/CI/runtime** | Trung vị thời gian từ câu hỏi đến khi mở đúng nguồn hoặc xác định đúng người | Portal có giảm ma sát? |
| **Incident/change task success** | Tỷ lệ tác vụ tìm dependency, business impact, deployment hoàn tất đúng | Graph có phục vụ công việc thực tế? |
| **Authorization correctness** | Kiểm thử quyền truy cập, filter, API và hành động | Có nguy cơ lộ metadata hoặc vượt quyền không? |

### 16.1. Ví dụ về coverage

Giả sử inventory độc lập và chính sách quản lý cấu hình xác định **80 Component production cần ánh xạ tới CMDB**. Trong số này, **60 Component có CI mapping được xác minh**:

~~~text
CMDB mapping coverage = 60 / 80 × 100% = 75%
~~~

Không lấy mẫu số chỉ từ các Component đã được mapping, vì tỷ lệ có thể luôn là 100% mà che giấu phần chưa được tiếp nhận. Cũng không nên yêu cầu mọi Component experimental hoặc library phải có CI nếu chính sách CMDB không quy định như vậy.

### 16.2. Độ bao phủ không bảo đảm độ đúng

Nếu 80/80 mapping đều tồn tại nhưng 20 mapping trỏ nhầm application service, coverage đạt 100% nhưng chất lượng dữ liệu chưa đạt. Hãy dùng thêm owner review, source ID, quan hệ và kiểm thử tình huống thực tế để đo **accuracy**, không chỉ đếm số field có giá trị.

Với runtime, một status được đồng bộ đều đặn cũng có thể sai ngữ cảnh nếu connector map nhầm production vùng A thành staging. Độ mới, độ chính xác và sự phù hợp môi trường phải được kiểm tra độc lập.

## 17. Bài tập thực hành: xây trang service hợp nhất thông tin

**Bối cảnh:** Công ty có system Commerce, application service “Checkout” trong CMDB và ba Component: checkout-api, pricing-worker, web-checkout. CMDB có một CI application service Checkout cùng các CI database/cluster; catalog mô tả các Component và API. Checkout-api đang có hai deployment production ở hai region, một deployment staging. CI/CD báo lần deploy mới nhất thành công, nhưng controller ở region B chưa đồng bộ revision và health snapshot gần nhất đã cũ.

**Yêu cầu:**

1. Vẽ sơ đồ quan hệ giữa business service, CI application service, ba Component, Resource orders-db và các deployment. Chỉ rõ những cạnh có ngữ nghĩa khác nhau.
2. Xác định nơi tra owner kỹ thuật, owner application service, repository, API contract, criticality nghiệp vụ, desired revision và observed health.
3. Chọn các field nên **đồng bộ vào software catalog** và các field nên **chỉ liên kết hoặc truy vấn on-demand**. Giải thích lý do.
4. Thiết kế mapping giữa checkout-api và CI Checkout trong CMDB khi một CI có thể chứa nhiều Component.
5. Mô tả trạng thái portal cần hiển thị nếu region B có dữ liệu health cũ và đang OutOfSync, trong khi region A Healthy/Synced.
6. Giải thích vì sao “CI/CD deploy job thành công” chưa đủ để báo “production Healthy”.
7. Nêu guardrail về quyền xem CI, quyền deploy và quyền truy cập logs/traces.
8. Chọn ít nhất ba KPI dữ liệu và hai KPI trải nghiệm developer cho đợt thử nghiệm.

**Gợi ý lời giải:** catalog chịu trách nhiệm canonical Component, API, owner ref, mô tả, repo/docs; CMDB cung cấp CI reference, application/business service và criticality theo policy; GitOps/runtime cung cấp desired/observed revision, health theo môi trường, region và thời điểm quan sát. Một CI Checkout có thể được mapping tới checkout-api và web-checkout mà không hợp nhất hai Component. Region B cần hiển thị riêng OutOfSync và Unknown/Stale nếu health quá hạn; không hiển thị một cờ “Production Healthy” duy nhất. Quyền xem metadata và quyền thao tác phải được kiểm tra ở API và hệ thống nguồn. Đo mapping coverage/accuracy, owner resolution, freshness, time-to-find và task completion.

## 18. Câu hỏi tự kiểm tra

1. Software catalog giải quyết câu hỏi nào tốt hơn một CMDB hướng quản lý cấu hình?
2. Vì sao CMDB có thể có dữ liệu gần thời gian thực mà vẫn không thay thế hoàn toàn observability/controller?
3. Có phải mỗi Component, mỗi CI, mỗi repository và mỗi Kubernetes Deployment đều ánh xạ một-một? Cho ví dụ phản chứng.
4. Phân biệt declared, desired, observed và recorded bằng ví dụ một lần triển khai.
5. Nếu catalog ghi lifecycle production, có thể kết luận service đang Healthy không?
6. Tại sao một CI trỏ tới nhiều Component không đồng nghĩa các Component đó trùng nhau?
7. Trong việc đánh giá thay đổi orders-db, catalog, CMDB và telemetry đóng góp những loại bằng chứng gì?
8. Vì sao cần lưu type, chiều và provenance của quan hệ thay vì chuyển mọi cạnh thành dependsOn?
9. Khi health từ GitOps cũ hơn ngưỡng policy, giao diện nên hiển thị gì?
10. Khi CMDB không trả một CI trong lần snapshot thất bại, có thể coi CI đã bị xóa không?
11. Nếu CMDB và catalog dùng hai khái niệm owner khác nhau, cần kiểm tra điều gì trước khi sửa metadata?
12. Quyền xem Component có đồng nghĩa quyền rollback deployment hoặc phê duyệt change record không?
13. Vì sao đồng bộ hai chiều không có field ownership có thể gây vòng lặp ghi dữ liệu?
14. Những KPI nào giúp phát hiện trường hợp catalog-to-CMDB coverage cao nhưng mapping sai?
15. Khi thiết kế golden path tạo service, cần ghi nhận những định danh nào để liên kết catalog với CI và deployment về sau?

## Kết luận

**Software catalog**, **CMDB** và **nguồn trạng thái vận hành trực tiếp** cùng mô tả hệ thống từ những góc nhìn khác nhau. Catalog phục vụ developer khám phá component, owner, API và hành trình self-service. CMDB phục vụ quản lý CI, quan hệ và quy trình quản lý cấu hình/thay đổi theo phạm vi tổ chức. Các controller và công cụ observability cung cấp trạng thái triển khai, hành vi và dấu hiệu sức khỏe có thời điểm quan sát.

Trong **Internal Developer Platform**, giá trị nằm ở việc **nối các góc nhìn bằng định danh, loại quan hệ, nguồn dữ liệu và ngữ nghĩa chính xác**. Một portal thuận tiện có thể là điểm bắt đầu chung mà vẫn tôn trọng quyền của hệ thống nguồn, hiển thị độ mới rõ ràng và đưa người dùng tới đúng công cụ để ra quyết định hoặc thực thi hành động an toàn.
