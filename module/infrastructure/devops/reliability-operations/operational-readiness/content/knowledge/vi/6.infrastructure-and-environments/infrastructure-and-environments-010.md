# Kiểm chứng khả năng dựng lại môi trường từ cấu hình được quản lý

Một môi trường production chỉ thực sự sẵn sàng vận hành khi tổ chức có thể giải thích nó được tạo ra từ cấu hình nào, ai kiểm soát cấu hình đó và có thể dựng lại một môi trường tương đương khi cần hay không. Nếu hạ tầng chỉ tồn tại nhờ thao tác thủ công, cấu hình nằm rải rác trên máy cá nhân hoặc một số bước khởi tạo chỉ có một người biết, việc phục hồi sau sự cố và bàn giao cho nhóm vận hành sẽ phụ thuộc vào trí nhớ. Operational Readiness Review (ORR) cần kiểm chứng rằng môi trường có thể được tái tạo một cách có kiểm soát từ các định nghĩa, phiên bản và dữ liệu trạng thái được quản lý.

Trong module DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, khả năng dựng lại môi trường là một phần của năng lực vận hành: nó hỗ trợ khôi phục, thay thế node, mở rộng, tạo môi trường kiểm thử, khắc phục drift và ứng phó thảm họa. Mục tiêu không phải chỉ là có một repository chứa Terraform, Ansible hay manifest. Nhóm phải chứng minh cấu hình đó có thể được áp dụng trong điều kiện thực tế, tạo ra tài nguyên đúng, tích hợp được với các phụ thuộc, triển khai được workload và được xác minh bằng các phép kiểm tra có thể lặp lại.

## 1. Khả năng dựng lại môi trường là gì?

Khả năng dựng lại môi trường (environment reproducibility/rebuildability) là năng lực tạo ra một môi trường mới hoặc phục hồi môi trường hiện có từ các cấu hình, phiên bản, dữ liệu trạng thái và quy trình đã được quản lý. Môi trường được dựng lại phải đáp ứng những thuộc tính đã xác định như mạng, compute, storage, identity, policy, runtime, observability và các kết nối cần thiết cho ứng dụng.

Một môi trường có thể được dựng lại khi:

- Định nghĩa hạ tầng và cấu hình được lưu trong nguồn quản lý có kiểm soát phiên bản.
- Phiên bản module, provider, image, package và công cụ được xác định rõ.
- Những giá trị khác nhau giữa development, staging và production được quản lý có chủ đích.
- Secrets và quyền truy cập được lấy từ hệ thống quản lý an toàn.
- State và metadata cần thiết để quản lý tài nguyên được bảo vệ, sao lưu và có quy trình phục hồi.
- Quy trình bootstrap và thứ tự phụ thuộc được ghi nhận.
- Có thể chạy lại quy trình trên môi trường sạch hoặc môi trường thay thế.
- Kết quả được kiểm tra tự động hoặc theo checklist có bằng chứng.

Không nên đồng nhất “có Infrastructure as Code (IaC)” với “có thể dựng lại”. Code có thể thiếu module, phụ thuộc vào tài khoản cá nhân, tham chiếu image không còn tồn tại, chứa giá trị cấu hình không được lưu, hoặc chỉ chạy được vì môi trường hiện tại có những thao tác thủ công chưa được ghi nhận. Khả năng dựng lại phải được kiểm chứng bằng một lần thực thi có kiểm soát.

### Dựng lại không nhất thiết có nghĩa mọi giá trị giống hệt

Hai môi trường có thể tương đương về kiến trúc và chính sách nhưng khác về định danh tài nguyên, địa chỉ IP, khóa mã hóa, dữ liệu và quy mô. Cần phân biệt:

- **Tương đương cấu hình (configuration equivalence):** Các thành phần, phiên bản, chính sách, kết nối và hành vi vận hành đáp ứng cùng yêu cầu.
- **Tái tạo cùng định danh (identity-preserving recovery):** Khôi phục tài nguyên hoặc dịch vụ với định danh, dữ liệu và liên kết cần thiết để consumer tiếp tục hoạt động.
- **Tái tạo dữ liệu (data recovery):** Khôi phục dữ liệu từ backup, snapshot, replication hoặc log theo mục tiêu RPO.

Việc tạo lại máy chủ mới có thể đáp ứng configuration equivalence nhưng chưa đủ để khôi phục dịch vụ nếu DNS, certificate, database state, khóa mã hóa hoặc dữ liệu giao dịch không được phục hồi. ORR cần xác định loại khả năng phục hồi nào được yêu cầu cho từng thành phần.

## 2. Cấu hình được quản lý và nguồn chuẩn

Cấu hình được quản lý (managed configuration) là định nghĩa có chủ sở hữu, phiên bản, quy trình thay đổi, quyền truy cập và cách kiểm chứng. Nguồn chuẩn (source of truth) là nơi được tổ chức công nhận để xác định cấu hình mong muốn tại một thời điểm.

Nguồn chuẩn có thể bao gồm:

| Loại cấu hình | Nguồn quản lý thường dùng | Nội dung cần kiểm soát |
|---|---|---|
| Hạ tầng | Repository IaC | Network, compute, storage, load balancer, database, IAM và policy |
| Cấu hình hệ điều hành/runtime | Configuration management, image pipeline | Package, service, kernel setting, agent và hardening |
| Nền tảng container | Helm chart, Kubernetes manifest, GitOps repository | Namespace, workload, resource, network policy, secret reference và autoscaling |
| Ứng dụng | Repository và release manifest | Version, feature flag, endpoint, runtime option và compatibility |
| Môi trường | Environment manifest hoặc parameter store | Region, size, quota, endpoint, domain và giá trị đặc thù |
| Chính sách bảo mật | Policy as Code hoặc hệ thống quản trị policy | Quyền, encryption, network rule, audit và guardrail |
| Secrets | Secret manager hoặc hệ thống quản lý khóa | Tham chiếu secret, quyền đọc, rotation và audit |

Không nhất thiết tất cả phải nằm trong một repository. Điều cần thiết là mỗi cấu hình có một nguồn được chỉ định, owner, cách thay đổi và liên kết rõ với release. Tránh duy trì cùng một giá trị trong nhiều nơi mà không có quy tắc xác định nguồn nào thắng khi chúng khác nhau.

### Cấu hình mong muốn và trạng thái thực tế

IaC mô tả trạng thái mong muốn (desired state). Công cụ quản lý so sánh trạng thái đó với tài nguyên thực tế và đề xuất hoặc thực hiện thay đổi để đưa hệ thống về trạng thái mong muốn. Trạng thái thực tế (actual state) có thể thay đổi do triển khai, autoscaling, thao tác khẩn cấp, thay đổi từ console hoặc hành vi của nhà cung cấp.

Với Terraform, state ghi nhận mối liên hệ giữa resource trong cấu hình và đối tượng thực tế. State không thay thế cấu hình mong muốn và không nên được xem là bản sao lưu duy nhất của hạ tầng. Với Kubernetes, controller liên tục đối chiếu desired state với actual state. Với Ansible, inventory, playbook, role và biến cấu hình xác định cách áp dụng cấu hình lên các node.

Một quy trình dựng lại cần xác định rõ:

- Đâu là định nghĩa mong muốn?
- Đâu là trạng thái hoặc metadata cần thiết để quản lý đối tượng hiện tại?
- Ai được quyền thay đổi từng nguồn?
- Thay đổi nào được tự động đồng bộ và thay đổi nào cần phê duyệt?
- Nếu cấu hình và tài nguyên thực tế khác nhau, ai điều tra và quyết định xử lý?

## 3. Quản lý phiên bản và phụ thuộc để tái tạo nhất quán

Một lần chạy IaC hôm nay có thể tạo ra kết quả khác ngày mai nếu module, provider, image hoặc package được tham chiếu bằng phiên bản trôi nổi. Khả năng dựng lại yêu cầu kiểm soát các thành phần tham gia quá trình tạo môi trường.

Những nội dung cần khóa hoặc quản lý phiên bản:

- Phiên bản công cụ IaC và configuration management.
- Provider, module và thư viện phụ thuộc.
- Base image, container image và package hệ điều hành.
- Phiên bản runtime, agent và ứng dụng.
- Schema hoặc API version của dịch vụ nền tảng.
- Template, policy và script bootstrap.
- Artifact được phát hành giữa các môi trường.

Ưu tiên tham chiếu phiên bản bất biến hoặc digest khi hệ thống hỗ trợ. Một tham chiếu như **latest** có thể thay đổi nội dung mà không tạo thay đổi rõ trong repository. Với package repository hoặc image registry, cần có chính sách lưu giữ artifact để một phiên bản cũ vẫn có thể được lấy lại khi phục hồi.

### Tái sử dụng module có kiểm soát

Module IaC dùng chung giúp giảm lặp lại và chuẩn hóa cấu hình. Tuy nhiên, thay đổi module dùng chung có thể tác động nhiều môi trường. Cần có:

- Phiên bản module được pin trong từng workload.
- Review thay đổi và changelog.
- Kiểm thử module độc lập và integration test với cấu hình đại diện.
- Quy trình nâng cấp có thể theo dõi và rollback.
- Owner chịu trách nhiệm tương thích và hỗ trợ.

Không nên cập nhật đồng loạt mọi môi trường chỉ vì module mới đã được phát hành. Thay đổi cần được đánh giá theo tác động và đưa qua quy trình promotion phù hợp.

### Artifact giống nhau, cấu hình theo môi trường

Ứng dụng nên được build một lần và promote cùng artifact đã kiểm thử qua các môi trường. Những khác biệt như endpoint, replica count, region, quota hoặc feature flag được cung cấp qua cấu hình môi trường được quản lý. Không rebuild một artifact khác cho production nếu việc build đó làm thay đổi nội dung thực thi mà không có dấu vết.

Sơ đồ luồng khái quát:

~~~mermaid
flowchart LR
    A[Thay đổi cấu hình trong Git] --> B[Review và kiểm tra]
    B --> C[Plan / Validate]
    C --> D[Phê duyệt]
    D --> E[Apply vào môi trường]
    E --> F[Kiểm tra tài nguyên và policy]
    F --> G[Triển khai artifact đã phát hành]
    G --> H[Smoke test và readiness check]
    H --> I[Thu thập bằng chứng ORR]
~~~

Quy trình thực tế có thể dùng pipeline, GitOps controller hoặc công cụ quản lý cấu hình. Dù dùng cách nào, phải biết ai phê duyệt thay đổi production và cách dừng hoặc quay lui khi kiểm tra thất bại.

## 4. Tách cấu hình, secrets, state và dữ liệu

Một trong những nguyên nhân khiến môi trường không thể dựng lại là các loại dữ liệu khác nhau bị trộn lẫn. Cấu hình có thể được lưu trong Git, nhưng secrets, state và dữ liệu nghiệp vụ cần cách quản lý riêng.

| Loại | Ví dụ | Cách quản lý |
|---|---|---|
| Cấu hình không nhạy cảm | Region, instance class, replica count, feature flag mặc định | Version control, review và pipeline |
| Secrets | Password, API token, private key, credential | Secret manager, quyền tối thiểu, rotation và audit |
| IaC state | Resource ID, attribute và mapping do công cụ quản lý | Backend an toàn, locking, backup và kiểm soát quyền |
| Dữ liệu nghiệp vụ | Database record, object, message hoặc file | Backup/replication, retention, encryption và restore test |
| Artifact | Image, package, binary và manifest | Registry có version/digest, access control và retention |
| Metadata phục hồi | DNS record, certificate, key reference, account/region mapping | Tài liệu có kiểm soát và quy trình khôi phục được thử |

### Secrets không nên nằm trong cấu hình nguồn

Repository có thể chứa tên secret hoặc đường dẫn tham chiếu, nhưng không nên chứa giá trị bí mật. Pipeline hoặc workload lấy secret từ secret manager bằng danh tính được cấp quyền phù hợp. Cần kiểm tra:

- Quyền đọc secret có giới hạn theo workload và môi trường.
- Không truyền secret qua command line hoặc log không an toàn.
- Rotation không làm dịch vụ mất kết nối hoặc cần restart ngoài kế hoạch.
- Có quy trình cấp lại hoặc phục hồi quyền truy cập khi môi trường được dựng ở vùng khác.
- Audit log ghi nhận truy cập và thay đổi.

Nếu một secret không thể phục hồi hoặc tái cấp, môi trường có thể dựng được nhưng không thể kết nối với dependency. Vì vậy, cần quản lý vòng đời credential và quy trình bootstrap identity như một phần của readiness.

### State backend và khả năng phục hồi

Với công cụ IaC có state, backend từ xa thường hỗ trợ chia sẻ, locking và kiểm soát truy cập. Hãy xác định:

- Ai được đọc, ghi hoặc khôi phục state?
- Lock được sử dụng để ngăn hai lần apply đồng thời như thế nào?
- Có versioning hoặc backup state không?
- Làm sao khôi phục state nếu backend lỗi hoặc bị xóa nhầm?
- Làm sao xử lý khi state mất mapping nhưng resource vẫn tồn tại?
- Có bảo vệ state khỏi lộ thông tin nhạy cảm không?

Không tạo mới toàn bộ tài nguyên chỉ vì state không còn. Trước tiên phải đối chiếu tài nguyên thực tế, backup state, import hoặc quy trình phục hồi phù hợp. Việc apply với state sai có thể tạo tài nguyên trùng, xóa nhầm hoặc thay đổi production.

## 5. Phụ thuộc bootstrap và thứ tự dựng môi trường

Môi trường có thể phụ thuộc vào các dịch vụ cần tồn tại trước khi pipeline bắt đầu. Ví dụ, pipeline cần identity để xác thực, secret manager để lấy credential, network để truy cập provider, DNS để phân giải endpoint và artifact registry để tải image. Nếu tất cả được dựng trong cùng một bước mà không có thứ tự bootstrap, quá trình phục hồi có thể rơi vào vòng phụ thuộc.

Hãy xác định các lớp dựng môi trường:

1. **Nền tảng gốc:** Account/subscription/project, billing, quota, identity khẩn cấp, network cơ bản và quyền triển khai.
2. **Dịch vụ nền tảng:** DNS, KMS, secret manager, artifact registry, state backend, logging và monitoring.
3. **Hạ tầng workload:** Compute, cluster, database, storage, load balancer và policy theo dịch vụ.
4. **Runtime và ứng dụng:** Agent, package, container workload, cấu hình ứng dụng và service discovery.
5. **Kiểm tra và bàn giao:** Smoke test, health check, alert test, xác nhận owner, runbook và quyền trực vận hành.

Không phải mọi tổ chức có đúng năm lớp này. Mục tiêu là làm rõ thứ tự và các điểm cần thao tác đặc biệt. Cần có cách bootstrap độc lập cho những dịch vụ mà pipeline phục hồi phụ thuộc vào, ví dụ quyền break-glass được kiểm soát hoặc bản sao cấu hình bootstrap được lưu ở nơi khác.

### Phân tích phụ thuộc theo thứ tự

| Thành phần | Cần trước khi dựng gì? | Nếu chưa có thì xử lý ra sao? |
|---|---|---|
| Identity / deployment role | Mọi thao tác tạo tài nguyên | Quy trình cấp quyền bootstrap và audit |
| Network / DNS | Provider API, state backend, registry, workload | Dựng network cơ bản trước hoặc dùng đường truy cập quản trị đã duyệt |
| KMS / Secret Manager | State encryption, secret retrieval, workload identity | Khôi phục khóa và quyền truy cập theo quy trình riêng |
| State backend | Quản lý hạ tầng bằng IaC | Khôi phục backend/state trước khi apply workload |
| Artifact registry | Lấy image/package đúng phiên bản | Registry replica hoặc quy trình phục hồi artifact |
| Monitoring / logging | Quan sát quá trình triển khai và vận hành | Tạo trước hoặc dùng kênh giám sát bootstrap độc lập |

Nếu một thành phần nằm trong chuỗi bootstrap nhưng không có phương án khôi phục, đó có thể là điểm lỗi duy nhất của toàn bộ quy trình dựng lại.

## 6. Quy trình dựng lại môi trường có thể lặp lại

Một quy trình có thể lặp lại phải có đầu vào, điều kiện tiên quyết, thứ tự, kết quả và tiêu chí thành công rõ ràng. Quy trình nên được tự động hóa tối đa nhưng vẫn có điểm kiểm soát cho thay đổi nhạy cảm.

### Bước 1: Chọn baseline và phạm vi

Ghi rõ môi trường nào cần dựng, phiên bản cấu hình, release ứng dụng, region, account/project, profile tài nguyên và mục tiêu phục hồi. Xác định môi trường là mới hoàn toàn, thay thế một thành phần, mở rộng hay khôi phục sau thảm họa. Mỗi trường hợp có thể yêu cầu xử lý state và dữ liệu khác nhau.

### Bước 2: Kiểm tra điều kiện tiên quyết

Xác nhận quyền, quota, network, DNS, KMS, secret manager, state backend, registry và các dependency bootstrap. Kiểm tra credential còn hiệu lực, artifact cần thiết còn tồn tại và người phê duyệt đã được xác định.

### Bước 3: Lấy cấu hình và khóa phiên bản

Checkout đúng commit hoặc tag đã được phê duyệt. Khóa provider/module/package/image theo phiên bản hoặc digest. Lấy các giá trị môi trường từ nguồn quản lý và tham chiếu secrets an toàn. Không chỉnh sửa cấu hình trực tiếp trên máy chạy pipeline mà không lưu lại thay đổi.

### Bước 4: Validate và tạo kế hoạch thay đổi

Chạy format, validate, lint, policy check và kiểm tra phụ thuộc. Với IaC, tạo plan để xác định resource sẽ thêm, sửa hoặc xóa. Review các thay đổi phá hủy, thay đổi quyền, network rule, storage và database. Nếu plan khác dự kiến, dừng để điều tra trước khi apply.

### Bước 5: Phê duyệt và áp dụng

Người có thẩm quyền phê duyệt thay đổi theo môi trường và mức rủi ro. Pipeline áp dụng cấu hình bằng identity được cấp quyền. Ghi lại commit, version, actor, thời gian, plan và kết quả. Tránh thao tác apply đồng thời vào cùng state hoặc cùng phạm vi tài nguyên.

### Bước 6: Kiểm tra cấu hình sau khi dựng

Xác nhận tài nguyên tồn tại, đúng thuộc tính, policy và kết nối. Kiểm tra route, DNS, certificate, security group/network policy, storage mount, database connectivity, runtime và telemetry. Kiểm tra trạng thái drift ngay sau khi apply.

### Bước 7: Triển khai workload và kiểm tra readiness

Triển khai đúng artifact, cấu hình môi trường và migration đã được phê duyệt. Chạy smoke test, health check, kiểm thử kết nối, kiểm tra log/metric/trace và thử tuyến cảnh báo. Xác nhận chức năng nghiệp vụ quan trọng hoạt động và có owner nhận trách nhiệm.

### Bước 8: Lưu bằng chứng và bàn giao

Lưu pipeline run, commit, plan/apply output đã loại bỏ dữ liệu nhạy cảm, kết quả policy/test, inventory tài nguyên, smoke test, dashboard và xác nhận vận hành. Cập nhật runbook nếu quy trình hoặc phụ thuộc thay đổi. Ghi rõ các bước thủ công còn lại và người chịu trách nhiệm.

## 7. Kiểm chứng bằng môi trường sạch hoặc môi trường thay thế

Một lần chạy pipeline thành công trên môi trường hiện tại không chứng minh rằng môi trường có thể được dựng lại từ đầu. Môi trường hiện tại có thể chứa tài nguyên hoặc cấu hình được tạo thủ công từ trước.

Phép kiểm chứng mạnh hơn là dựng lại trong môi trường sạch, sandbox hoặc tài khoản/namespace thay thế với cùng baseline đã quản lý. Bài kiểm tra cần xác nhận:

- Không cần file cấu hình riêng trên máy cá nhân.
- Không cần credential của một nhân viên cụ thể.
- Không cần thao tác console không được ghi nhận.
- Artifact và module được lấy từ registry/repository được quản lý.
- Pipeline có thể bootstrap các phụ thuộc cần thiết.
- Các tài nguyên tạo ra phù hợp với baseline và policy.
- Workload khởi động và kết nối được với dependency.
- Observability và cảnh báo hoạt động.
- Có thể chạy lại quy trình mà không tạo thay đổi ngoài dự kiến.

### Các kiểu kiểm thử

| Kiểu kiểm thử | Mục đích | Bằng chứng |
|---|---|---|
| Clean build | Dựng môi trường mới từ baseline | Pipeline run, inventory, policy check và smoke test |
| Rebuild một node | Thay thế máy hoặc worker bị lỗi | Node mới nhận đúng cấu hình, workload phục hồi và telemetry đầy đủ |
| Recreate một thành phần | Dựng lại database replica, cluster hoặc service | Kết quả provisioning, kết nối và kiểm tra dữ liệu |
| Disaster recovery exercise | Khôi phục tại vùng hoặc tài khoản dự phòng | Timeline, RTO/RPO thực tế, dữ liệu và xác nhận nghiệp vụ |
| Repeatability test | Chạy lại pipeline trên cùng baseline | Không có thay đổi ngoài dự kiến; kết quả idempotent |
| Drift remediation test | Tạo sai lệch có kiểm soát rồi phát hiện/khắc phục | Drift report, approval và kết quả reconcile |

Không phải mọi lần dựng lại đều cần xóa production để thử. Dùng sandbox, ephemeral environment, namespace hoặc một failure domain thay thế để xác minh. Với kiểm thử production, cần phạm vi, phê duyệt, giới hạn tác động, điều kiện dừng và phương án khôi phục.

### Idempotency và khả năng chạy lại

Một quy trình idempotent có thể chạy nhiều lần với cùng đầu vào mà không tạo ra thay đổi ngoài dự kiến sau khi hệ thống đã đạt trạng thái mong muốn. Điều này quan trọng khi pipeline bị gián đoạn hoặc người vận hành cần chạy lại bước thất bại.

Idempotency không có nghĩa mọi lệnh đều không tạo thay đổi. Lần chạy đầu tiên có thể tạo tài nguyên; lần tiếp theo cần nhận ra tài nguyên đã tồn tại và xác nhận trạng thái. Với thao tác không idempotent như tạo credential mới, gửi email, chạy migration hoặc phát hành giao dịch, cần cơ chế chống lặp và theo dõi trạng thái riêng.

## 8. Phát hiện và xử lý configuration drift

Configuration drift là sự khác biệt giữa trạng thái thực tế và trạng thái mong muốn được quản lý. Drift có thể xuất hiện do:

- Thay đổi trực tiếp trên cloud console hoặc máy chủ.
- Hotfix khẩn cấp chưa được đưa lại vào repository.
- Autoscaling hoặc hệ thống tự điều chỉnh tài nguyên.
- Provider thay đổi giá trị mặc định hoặc API behavior.
- Pipeline áp dụng không đầy đủ hoặc bị gián đoạn.
- Một nhóm khác thay đổi tài nguyên dùng chung.
- Secrets, certificate hoặc policy được rotate theo quy trình riêng.

Không phải mọi khác biệt đều là drift cần tự động sửa. Một số thuộc tính được quản lý động hoặc được hệ thống vận hành thay đổi có chủ đích. Cần xác định rõ tài nguyên nào do IaC quản lý, tài nguyên nào được phép thay đổi tự động và thuộc tính nào cần bỏ qua trong phép so sánh.

### Quy trình xử lý drift

1. Phát hiện bằng plan, refresh, GitOps diff, config compliance hoặc inventory comparison.
2. Phân loại drift: thay đổi được phê duyệt, thay đổi khẩn cấp, thay đổi tự động hay thay đổi trái quy trình.
3. Xác định tác động đến bảo mật, khả năng phục hồi, hiệu năng và phụ thuộc.
4. Chọn hành động: đưa thay đổi hợp lệ vào source of truth, reconcile về cấu hình chuẩn hoặc giữ ngoại lệ có thời hạn.
5. Review và phê duyệt thay đổi nếu cần.
6. Áp dụng trong cửa sổ phù hợp, kiểm tra kết quả và đóng phát hiện.
7. Ghi nguyên nhân gốc và cải tiến quyền, pipeline hoặc quy trình để tránh tái diễn.

Không chạy auto-remediation mù quáng trên production. Một plan có thể cho thấy công cụ muốn xóa resource do state mapping sai, trong khi resource đó đang chứa dữ liệu. Phải kiểm tra tác động, state và ownership trước khi apply.

### Ví dụ drift

Một kỹ sư tạm thời mở rộng network rule để điều tra kết nối. Thao tác này giúp xử lý sự cố nhưng không được cập nhật vào IaC. Lần plan tiếp theo báo rule sẽ bị thu hẹp. Nếu apply ngay, kết nối có thể bị gián đoạn; nếu bỏ qua vô thời hạn, môi trường tiếp tục có quyền truy cập rộng hơn thiết kế.

Quy trình đúng là ghi nhận thay đổi khẩn cấp, đánh giá lý do và thời hạn, cập nhật cấu hình chuẩn nếu thay đổi được giữ lại hoặc khôi phục rule theo thiết kế, sau đó xác minh kết nối và policy. Bằng chứng ORR cần cho thấy drift được phát hiện, có owner và được xử lý theo quy trình.

## 9. Giữ tính tương đương giữa các môi trường

Development, staging và production không cần cùng quy mô, nhưng nên chia sẻ các nguyên tắc kiến trúc, cách triển khai, policy và đường đi cấu hình đủ để kết quả kiểm thử có ý nghĩa.

Những khác biệt nên được quản lý rõ:

- Region, zone và account/project.
- Instance size, replica count, storage class và quota.
- Endpoint, domain, certificate và secret reference.
- Data source và dữ liệu kiểm thử.
- Feature flag, giới hạn lưu lượng và chính sách truy cập.
- Tích hợp với provider hoặc hệ thống bên ngoài.

Tránh duy trì các nhánh cấu hình riêng biệt không có quy tắc promotion. Có thể dùng một module chung với biến môi trường hoặc overlay được kiểm soát. Cấu hình production phải được review độc lập và bảo vệ quyền ghi, nhưng vẫn dùng cùng định nghĩa cơ sở đã kiểm thử.

### Promotion giữa môi trường

Một luồng promotion tốt giữ nguyên artifact và commit đã được kiểm thử, đồng thời thay các giá trị cấu hình theo môi trường. Mỗi lần promotion cần ghi:

- Artifact/version/digest.
- Commit hoặc tag của cấu hình.
- Bộ giá trị môi trường hoặc phiên bản parameter set.
- Kết quả kiểm thử trước đó.
- Người phê duyệt và thời điểm.
- Kết quả triển khai và xác minh sau triển khai.

Nếu production cần một khác biệt kiến trúc vì lý do tải hoặc bảo mật, hãy mô tả khác biệt đó và bổ sung phép kiểm tra riêng. Không giả định staging hoàn toàn đại diện nếu cấu hình hoặc phụ thuộc khác biệt đáng kể.

## 10. Khôi phục dữ liệu và hạ tầng trong cùng một kế hoạch

Dựng lại hạ tầng không tự khôi phục dữ liệu. Một môi trường mới có thể có đủ VM, cluster, database instance và network nhưng không có dữ liệu hoặc khóa để đọc dữ liệu backup. Kế hoạch phục hồi cần liên kết provisioning với backup, restore, DNS, identity, certificate và các dịch vụ phụ thuộc.

### Các thành phần cần xem xét

| Thành phần | Nội dung phục hồi |
|---|---|
| IaC repository và module | Commit/tag, module/provider version và artifact cần thiết |
| State backend | Backup/version state, locking và quyền truy cập |
| Identity và quyền | Deployment role, workload identity, break-glass và audit |
| KMS và secrets | Khóa, secret reference, quyền giải mã và rotation |
| Network và DNS | VPC/VNet, route, firewall, resolver, zone và record |
| Compute và platform | Cluster, node pool, VM, storage class và runtime |
| Database và object storage | Backup, snapshot, log, encryption, restore và consistency check |
| Application artifact | Image/package đúng digest, manifest và migration |
| Observability | Agent, collector, dashboard, alert rule và notification route |
| Tích hợp bên ngoài | Certificate, allowlist, callback URL, quota và credential |

### RTO và RPO

RTO (Recovery Time Objective) là thời gian mục tiêu để khôi phục dịch vụ sau gián đoạn. RPO (Recovery Point Objective) là mức mất dữ liệu tối đa theo thời gian mà tổ chức chấp nhận. Hai mục tiêu cần được xác định theo hành trình nghiệp vụ và được kiểm chứng bằng diễn tập.

Không nên lấy thời gian pipeline chạy xong làm RTO. RTO thường bao gồm phát hiện, quyết định, cấp quyền, dựng hạ tầng, khôi phục dữ liệu, cấu hình tích hợp, triển khai workload, xác minh và mở lưu lượng. Một số bước có thể chạy song song, nhưng các dependency bootstrap có thể buộc thực hiện tuần tự.

Ghi lại thời gian thực tế của từng bước trong bài diễn tập. Nếu RTO không đạt, xác định nút thắt và điều chỉnh kiến trúc hoặc quy trình. Nếu backup có tuổi dữ liệu lớn hơn RPO, cần thay đổi tần suất backup, replication hoặc log shipping.

## 11. Bảo vệ quy trình dựng lại và quyền triển khai

Pipeline dựng môi trường thường có quyền tạo tài nguyên, cấp quyền, mở network, tạo database hoặc thay đổi policy. Nếu pipeline bị xâm phạm hoặc cấu hình nguồn bị thay đổi trái phép, tác động có thể rất lớn.

Các kiểm soát cần có:

- Quyền pipeline theo nguyên tắc least privilege và phạm vi môi trường.
- Tách quyền đọc, plan, approve và apply khi mức rủi ro yêu cầu.
- Bảo vệ nhánh, yêu cầu review và kiểm soát thay đổi.
- Lưu audit log cho commit, pipeline run, actor và kết quả apply.
- Scan secrets, dependency và policy trước khi triển khai.
- Xác minh artifact và module từ registry đáng tin cậy.
- Không cho pipeline production dùng credential cá nhân.
- Bảo vệ state, backup, signing key và secret manager.
- Có quy trình thu hồi quyền khi nhân sự hoặc workload thay đổi.

Với thay đổi khẩn cấp, có thể cần break-glass access. Quyền này phải có điều kiện sử dụng, thời hạn, ghi log, thông báo và review sau sự cố. Mọi thay đổi khẩn cấp cần được đưa trở lại source of truth hoặc được hoàn tác có kiểm soát để tránh drift kéo dài.

## 12. Bằng chứng cần có trong Operational Readiness Review

ORR không chỉ xác nhận repository tồn tại. Reviewer cần kiểm tra khả năng thực thi và phục hồi trong phạm vi đã cam kết.

| Chủ đề | Bằng chứng | Câu hỏi đánh giá |
|---|---|---|
| Source of truth | Repository, owner, branch protection, review history | Cấu hình chuẩn nằm ở đâu và ai được thay đổi? |
| Phiên bản | Tool/provider/module/image/package version | Có thể lấy lại đúng thành phần đã triển khai không? |
| Pipeline | Pipeline definition, permission, run history và log | Quy trình có thể chạy mà không phụ thuộc máy cá nhân không? |
| Bootstrap | Sơ đồ phụ thuộc, tài khoản, identity, network và state backend | Có thể khởi tạo các thành phần cần thiết theo đúng thứ tự không? |
| Secrets | Secret manager reference, access policy, rotation record | Môi trường mới có thể lấy credential an toàn không? |
| State | Backend, locking, backup và restore evidence | Có thể tiếp tục quản lý tài nguyên và phục hồi mapping không? |
| Clean rebuild | Kết quả dựng môi trường sạch hoặc sandbox | Có thể tạo môi trường từ baseline đã quản lý không? |
| Repeatability | Kết quả chạy lại, plan/diff sau apply | Lần chạy tiếp theo có tạo thay đổi ngoài dự kiến không? |
| Drift | Drift report, incident/change record và remediation | Sai lệch có được phát hiện, phân loại và xử lý không? |
| Environment parity | So sánh cấu hình giữa staging và production | Khác biệt có chủ đích và được kiểm soát không? |
| Data recovery | Backup/restore test, RTO/RPO và consistency check | Hạ tầng và dữ liệu có thể được phục hồi cùng nhau không? |
| Security | IAM, policy, audit, secret scan và artifact provenance | Quy trình dựng lại có quyền phù hợp và có thể truy vết không? |
| Handover | Runbook, owner, lịch trực, quyền truy cập và escalation | Nhóm vận hành có thể thực hiện hoặc điều phối rebuild không? |

Một bằng chứng tốt phải đúng phiên bản và phạm vi, có thời điểm, người thực hiện, kết quả và liên kết nguồn. Ảnh chụp màn hình đơn lẻ có thể hỗ trợ nhưng không thay thế pipeline run hoặc báo cáo có thể tái kiểm tra. Nếu chỉ có kế hoạch dựng lại mà chưa từng thực hiện, ghi rõ là chưa được kiểm chứng.

### Tiêu chí readiness tối thiểu

Trước khi bàn giao dịch vụ, cần chứng minh:

- Cấu hình hạ tầng và runtime có nguồn chuẩn cùng owner.
- Phiên bản module, provider, image và artifact được xác định.
- Secrets, state và dữ liệu được quản lý theo cơ chế phù hợp.
- Bootstrap dependency và thứ tự dựng được ghi nhận.
- Có quy trình dựng mới hoặc thay thế đã chạy thành công trong môi trường phù hợp.
- Có kiểm tra sau apply và sau triển khai workload.
- Drift có thể được phát hiện và xử lý.
- Quyền production và phê duyệt được kiểm soát.
- Backup/restore và mục tiêu phục hồi được kiểm chứng theo mức quan trọng.
- Nhóm vận hành có runbook, quyền truy cập và đầu mối hỗ trợ.

Nếu một bước chỉ thực hiện được bằng thao tác thủ công, hãy ghi rõ người thực hiện, quyền cần có, hướng dẫn, bằng chứng và cách xử lý khi người đó vắng mặt. Các bước thủ công quan trọng nên được tự động hóa hoặc diễn tập để giảm phụ thuộc vào cá nhân.

## 13. Ví dụ: dựng lại môi trường cho dịch vụ xử lý đơn hàng

Giả sử Order Processing API chạy trên một cụm Kubernetes, dùng database managed, message broker, secret manager và hệ thống quan sát tập trung. Nhóm cần chứng minh có thể tạo lại môi trường production tại một vùng dự phòng nếu vùng chính gặp sự cố.

**Nguồn chuẩn:** Repository IaC quản lý network, cluster, database parameter, load balancer và policy. Repository GitOps quản lý namespace, deployment, service account, resource request/limit và network policy. Release manifest xác định image digest. Secret manager lưu credential và certificate; repository chỉ chứa tham chiếu.

**Bootstrap:** Nhóm khôi phục account role và quyền triển khai; tạo network và DNS; xác minh KMS/secret manager; khôi phục state backend; tạo cluster và database; cấu hình broker, observability và workload identity.

**Triển khai:** Pipeline lấy đúng commit và artifact đã phát hành. Plan được review, phê duyệt rồi apply. GitOps controller triển khai workload với cấu hình vùng dự phòng. Database được restore từ backup/log theo RPO đã thống nhất. Các migration được kiểm tra tương thích trước khi chạy.

**Xác minh:** Nhóm kiểm tra network path, DNS, certificate, quyền truy cập secret, database connectivity, consumer lag, queue, log/metric/trace và cảnh báo. Smoke test tạo một đơn thử nghiệm, xác nhận trạng thái và sự kiện được xử lý đúng. Sau đó kiểm tra đối soát và mở lưu lượng theo kế hoạch.

**Bằng chứng ORR:** Lưu pipeline run, commit IaC/GitOps, image digest, plan/apply result, thời gian bootstrap, thời gian restore, kết quả consistency check, smoke test, alert test và biên bản diễn tập. So sánh thời gian thực tế với RTO/RPO. Nếu database restore mất lâu hơn mục tiêu, đây là khoảng trống cần xử lý trước khi kết luận khả năng phục hồi đã đạt.

Ví dụ cho thấy việc dựng được cluster mới chỉ là một phần. Môi trường chỉ sẵn sàng khi identity, secrets, state, data, broker, observability và hành trình nghiệp vụ cũng được phục hồi và xác minh.

## 14. Mẫu hồ sơ kiểm chứng khả năng dựng lại

Có thể dùng cấu trúc sau để ghi nhận một bài kiểm chứng. Điều chỉnh trường theo công cụ và mô hình quản trị thực tế.

~~~yaml
environment_rebuild_test:
  environment: "order-processing-production-dr"
  purpose: "Kiểm chứng dựng lại môi trường từ cấu hình được quản lý"
  baseline:
    infrastructure_commit: "[commit đã phê duyệt]"
    platform_config_commit: "[commit đã phê duyệt]"
    application_artifact: "[image digest]"
    toolchain:
      iac: "[version]"
      provider: "[version]"
      module: "[version]"
  prerequisites:
    identity: "verified"
    network_and_dns: "verified"
    kms_and_secrets: "verified"
    state_backend: "restored_and_locked"
    artifact_registry: "available"
  execution:
    pipeline_run: "[run id]"
    operator: "[role or team]"
    started_at: "[timestamp]"
    completed_at: "[timestamp]"
    result: "passed_with_findings"
  validation:
    infrastructure_policy: "passed"
    workload_smoke_test: "passed"
    observability_alert_test: "passed"
    data_consistency: "pending"
  recovery_targets:
    rto_target: "[approved target]"
    rto_actual: "[measured duration]"
    rpo_target: "[approved target]"
    rpo_actual: "[measured data loss window]"
  findings:
    - item: "Xác nhận consistency sau restore"
      owner: "[responsible team]"
      due: "[date]"
  approval:
    reviewer: "[operations reviewer]"
    decision_maker: "[authorized role]"
~~~

Các giá trị trong dấu ngoặc vuông là chỗ điền dữ liệu thực tế. Không dùng mẫu này như bằng chứng đã hoàn thành. Kết quả cần liên kết đến pipeline run, báo cáo kiểm thử, backup/restore record và quyết định được lưu trong hệ thống quản lý.

## 15. Những sai lầm thường gặp

**Có IaC nhưng chưa thử dựng lại.** Code có thể thiếu dependency hoặc dựa vào tài nguyên thủ công. Chạy clean rebuild trong môi trường cô lập và lưu kết quả.

**Không khóa phiên bản.** Module, provider hoặc image thay đổi khiến lần dựng sau tạo kết quả khác. Pin phiên bản hoặc digest và quản lý artifact retention.

**Đưa secrets vào Git hoặc log pipeline.** Điều này tạo rủi ro lộ credential và khiến phục hồi phụ thuộc vào một bí mật không được quản lý. Dùng secret manager và workload identity.

**Coi state là cấu hình chuẩn hoặc backup đầy đủ.** State chỉ là metadata quản lý tài nguyên và có thể chứa thông tin nhạy cảm. Bảo vệ, backup và kiểm tra khả năng khôi phục riêng.

**Bỏ qua bootstrap dependency.** Pipeline không thể dựng secret manager hoặc state backend nếu chính nó phụ thuộc vào chúng. Xác định lớp bootstrap và quy trình phục hồi độc lập.

**Dùng môi trường staging khác biệt không được ghi nhận.** Kiểm thử có thể không đại diện production. Quản lý overlay và đánh giá tác động của khác biệt.

**Tự động sửa drift không kiểm tra.** Apply có thể xóa hoặc thay đổi resource đang chứa dữ liệu. Phân loại drift, kiểm tra plan và phê duyệt trước khi reconcile.

**Chỉ kiểm tra tài nguyên đã tạo.** VM hoặc cluster tồn tại không có nghĩa workload hoạt động. Kiểm tra kết nối, dữ liệu, observability, cảnh báo và hành trình nghiệp vụ.

**Đo RTO chỉ bằng thời gian provisioning.** Khôi phục còn gồm quyền, data restore, DNS, workload, kiểm tra và mở lưu lượng. Đo toàn bộ chuỗi phục hồi.

**Không đưa thay đổi khẩn cấp về source of truth.** Drift tích tụ và lần dựng lại có thể làm mất hotfix quan trọng. Cập nhật cấu hình chuẩn hoặc hoàn tác sau khi xử lý sự cố.

## 16. Checklist kết thúc đánh giá

Trước khi ORR xác nhận khả năng dựng lại môi trường, hãy kiểm tra:

- Source of truth, owner và quy trình review đã rõ.
- Cấu hình hạ tầng, runtime, policy và môi trường được quản lý phiên bản.
- Toolchain, provider, module, image và artifact có thể lấy lại đúng phiên bản.
- Secrets được tham chiếu từ hệ thống an toàn; quyền bootstrap và rotation đã được xác nhận.
- State backend có locking, backup và quy trình phục hồi đã được kiểm chứng.
- Phụ thuộc bootstrap có thứ tự và phương án khi thành phần gốc gặp lỗi.
- Clean rebuild hoặc bài kiểm thử môi trường thay thế đã chạy thành công.
- Quy trình chạy lại không tạo thay đổi ngoài dự kiến.
- Drift được phát hiện, phân loại, phê duyệt và khắc phục.
- Khác biệt giữa các môi trường được ghi nhận và có lý do.
- Backup/restore dữ liệu được thử cùng quy trình dựng hạ tầng.
- RTO/RPO thực tế được đo và so sánh với mục tiêu đã duyệt.
- Workload, kết nối, telemetry, cảnh báo và hành trình nghiệp vụ được xác minh.
- Runbook, quyền truy cập, owner và đầu mối escalation đã được bàn giao.
- Các khoảng trống còn lại có người chịu trách nhiệm, thời hạn và quyết định chấp nhận đúng thẩm quyền.

Khả năng dựng lại môi trường chỉ được chứng minh khi nhóm có thể tạo hoặc phục hồi môi trường từ cấu hình được quản lý, lấy đúng phụ thuộc và dữ liệu cần thiết, xác minh hành vi sau triển khai và lưu lại bằng chứng có thể kiểm tra. Khi đó, việc thay thế hạ tầng, mở rộng hoặc khôi phục sau sự cố trở thành một năng lực vận hành có thể lặp lại thay vì một quy trình phụ thuộc vào trí nhớ của một vài cá nhân.
