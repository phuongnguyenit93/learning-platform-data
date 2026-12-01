# Xác định trách nhiệm cập nhật sau khi dự án đã được tạo từ template

## 1. Bài toán: tạo dịch vụ xong, ai giữ nó luôn đúng chuẩn?

Trong **Internal Developer Platform (IDP)**, project template giúp lập trình viên khởi tạo dịch vụ qua một lộ trình chuẩn: tạo repository, cấu trúc ứng dụng, pipeline, metadata service catalog, cấu hình triển khai và quan sát. Nhưng khi dịch vụ đã được tạo, template nguồn và mã nguồn ứng dụng **bắt đầu có vòng đời riêng**.

Giả sử nhóm Checkout tạo `orders-api` bằng template `node-http-service@2.1.0`. Ba tháng sau, đội nền tảng phát hành `2.2.0` với pipeline an toàn hơn, dependency mới và hướng dẫn vận hành được cập nhật. Câu hỏi không đơn giản là “ai cập nhật template?”, mà là:

- Template mới có làm thay đổi repository `orders-api` đã tồn tại không?
- Ai chịu trách nhiệm theo dõi các bản vá bảo mật và quyết định nâng cấp?
- Đội nền tảng có quyền tự sửa hoặc deploy mã của đội Checkout không?
- Ai xử lý khi reusable workflow hoặc dịch vụ cấp phát dùng chung bị lỗi?
- Khi đội sở hữu không phản hồi một thay đổi bắt buộc, tổ chức dùng cơ chế nào để quản lý rủi ro?
- Khi dịch vụ ngừng hoạt động hoặc đổi đội sở hữu, ai cập nhật catalog và dọn hạ tầng?

Một IDP vận hành như **sản phẩm nội bộ** phải trả lời rõ các câu hỏi đó trong **hợp đồng hỗ trợ và cập nhật sau khởi tạo**, không chỉ trong tài liệu hướng dẫn tạo repository.

> Nguyên tắc xuyên suốt: **đội sản phẩm sở hữu hành vi và vòng đời dịch vụ của mình; đội nền tảng sở hữu các năng lực, hợp đồng và cơ chế vận hành dùng chung.** Những trách nhiệm giao thoa cần người chịu trách nhiệm cuối cùng, thời hạn và luồng chuyển giao cụ thể.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt phần được sinh một lần với phần tiếp tục được quản lý tập trung.
2. Lập bản đồ ownership cho mã nguồn, workflow, dependency, module hạ tầng, policy, catalog và tài liệu.
3. Xác định cách đưa cập nhật template hoặc shared component đến các repository đã tạo.
4. Thiết kế quy trình nâng cấp, review, rollout, kiểm thử, rollback và ngoại lệ.
5. Giải quyết thay đổi owner, mất hỗ trợ, lỗ hổng khẩn cấp và việc ngừng hoạt động dịch vụ.
6. Theo dõi mức độ cập nhật và chất lượng trải nghiệm developer bằng dữ liệu đo được.

## 2. Nhận diện chính xác đối tượng được cập nhật

Có nhiều hình thức “tạo từ template”, mỗi hình thức ảnh hưởng khác nhau đến việc cập nhật về sau.

| Loại nội dung | Cơ chế điển hình | Thay template nguồn có cập nhật bản đang dùng? | Trách nhiệm cơ bản |
| --- | --- | --- | --- |
| **Snapshot được sinh** | `src/`, `README.md`, `catalog-info.yaml` được render rồi commit | **Không** | Đội sở hữu repo duy trì; nền tảng cung cấp bản mẫu và công cụ nâng cấp |
| **Dependency được pin** | SDK logging/telemetry, package bảo mật, Docker base image | **Không**, cho đến khi đổi ref/lockfile và build lại | Nhà cung cấp package phát hành; đội ứng dụng nâng và kiểm tra |
| **Reusable CI workflow được pin** | CI gọi commit SHA hoặc version được duyệt | **Không**, nếu ref bất biến | Nền tảng duy trì workflow; đội ứng dụng nâng ref theo quy trình |
| **Module hạ tầng có phiên bản** | Terraform module, Helm chart, GitOps bundle | **Không**, nếu phiên bản được khóa | Nền tảng duy trì module; owner tài nguyên đánh giá plan và apply |
| **Dịch vụ runtime dùng chung** | Secret manager, service discovery, policy API | **Có thể ảnh hưởng ngay** khi backend trung tâm thay đổi | Nền tảng quản lý tương thích, SLO, canary và rollback |
| **Chính sách thực thi tập trung** | IAM, quota, admission, repository ruleset | **Có thể áp dụng cho nhiều dịch vụ** theo phạm vi hiệu lực | Chủ chính sách định nghĩa; hệ thống thực thi và các owner phối hợp |
| **Dữ liệu catalog đồng bộ từ repo** | Metadata entity/version/owner trong repository | **Theo nguồn dữ liệu được chỉ định** | Đội sở hữu metadata riêng; nền tảng quản lý schema và cơ chế đồng bộ |

Phải phân biệt **thay đổi nguồn cung cấp** với **thay đổi bản đang chạy**. Một bản SDK mới được phát hành không tự thay image đã triển khai. Trong khi đó, thay đổi hành vi của API quản lý secret có thể ảnh hưởng những dịch vụ đang gọi API ngay lập tức. Chính sách cập nhật cần bắt đầu từ cơ chế phụ thuộc thực tế, thay vì dựa vào từ “template”.

### Ví dụ vòng đời sau khởi tạo

~~~mermaid
flowchart LR
    A[Template node-http-service v2.1] -->|Scaffold một lần| B[Repo orders-api]
    B -->|Owner bảo trì| C[Mã nguồn, test, docs]
    B -->|Pin version| D[Reusable CI / SDK / IaC]
    D -->|PR nâng cấp| B
    B -->|Gọi runtime| E[Platform API / secret manager]
    F[Template v2.2] -->|Dùng khi tạo mới| G[Repo mới]
    F -.->|Đề xuất migration| B
~~~

Đường nét đứt biểu thị **đề xuất nâng cấp có điều kiện**. Không có cơ chế tự nhiên nào để một skeleton đã render thành repository nhận mọi sửa đổi tương lai của template nguồn.

## 3. Thiết kế hợp đồng sở hữu từ thời điểm tạo dịch vụ

**Handoff** không nên chỉ là trả về một URL Git. IDP cần chuyển giao sản phẩm có trạng thái rõ, trách nhiệm rõ, dấu vết phiên bản và điểm liên hệ cho các sự cố tương lai.

### Những thông tin phải xác định khi tạo

- **Service owner:** đội chịu trách nhiệm về tính đúng đắn của ứng dụng, mức độ sẵn sàng, dữ liệu và việc cập nhật mã riêng.
- **Platform capability owner:** đội duy trì template, reusable workflow, module hạ tầng, platform API hoặc bộ telemetry dùng chung.
- **Policy authority:** nhóm được tổ chức ủy quyền quản lý tiêu chuẩn bảo mật, chi phí, tuân thủ và ngoại lệ.
- **Runtime/operational responder:** người hoặc nhóm xử lý cảnh báo của dịch vụ theo mô hình vận hành thực tế; không tự suy ra lịch trực từ tên owner.
- **Change approver:** ai được duyệt merge/deploy đối với repository và môi trường, đặc biệt production.
- **Support route:** kênh hỗ trợ khi vấn đề đến từ template hoặc nền tảng; nơi escalation khi không rõ nguồn lỗi.

Các vai trò có thể thuộc cùng một đội trong tổ chức nhỏ. Nhưng hợp đồng cần xác định **trách nhiệm theo thành phần** để không xảy ra tình huống đội nào cũng nghĩ bên kia sẽ sửa.

### Ma trận trách nhiệm (ví dụ RACI)

Trong bảng, **A** = người/đội chịu trách nhiệm cuối cùng, **R** = trực tiếp thực hiện, **C** = được tham vấn, **I** = được thông báo. Đây là một **mô hình đề xuất**; quyền phê duyệt thực tế phải phù hợp cấu trúc tổ chức.

| Công việc | Platform Team | Service Owner | Security/Policy | Vận hành/SRE (nếu có) |
| --- | --- | --- | --- | --- |
| Thiết kế và phát hành template mới | A/R | C | C | I |
| Sửa lỗi generator/template nguồn | A/R | C | C khi liên quan | I |
| Cập nhật business code và unit test | C | A/R | I | C |
| Phát hành reusable CI/SDK/IaC | A/R | C | C | C |
| Review/merge PR nâng dependency vào repo ứng dụng | R tạo PR/hỗ trợ | A/R đánh giá và merge | C nếu có rủi ro | C |
| Định nghĩa policy bắt buộc | R triển khai kỹ thuật | C | A/R về quyết định chính sách | C |
| Áp policy ở provisioning/admission | A/R trong phạm vi platform | I/C | A với ngoại lệ | C |
| Sửa catalog metadata riêng của dịch vụ | C | A/R | I | C |
| Incident do bug trong shared component | A/R xử lý thành phần chung | R giảm tác động đến dịch vụ | C | C/R theo mô hình trực |
| Incident do business logic của service | C | A/R | I | C/R theo mô hình trực |
| Quyết định ngừng/di chuyển dịch vụ | C/R dọn tài nguyên được giao | A về nhu cầu/vòng đời | C | C |

Ma trận RACI nên có **một A rõ ràng cho mỗi quyết định**. Một hàng có thể có nhiều R, nhưng không nên để quyền quyết định cuối cùng bị chia đôi mà không có cơ chế xử lý bất đồng. “Platform sở hữu công cụ” không có nghĩa platform tự động sở hữu mọi ứng dụng do công cụ tạo ra.

### Phân quyền bằng kỹ thuật, không chỉ bằng văn bản

Hợp đồng ownership cần được phản ánh trong Git host, catalog và provisioning API:

- CODEOWNERS, nhóm có quyền merge và branch protection phù hợp repo.
- Catalog `spec.owner` hoặc trường tương đương, được đối chiếu với identity/group có thật.
- Quyền API chỉ cho owner hoặc người được ủy quyền xin tài nguyên; không tin chuỗi `ownerTeam` do caller tự gửi.
- Tài khoản CI/CD và secret có quyền tối thiểu theo môi trường.
- Chính sách của provider/admission chặn hành động vượt quyền, kể cả khi pipeline bị thay đổi.

## 4. Nguồn sự thật và dấu vết để biết repo nào cần cập nhật

Không thể hỗ trợ nâng cấp hàng trăm repo nếu không biết repo được sinh từ đâu, đang dùng những thành phần nào và do ai sở hữu.

### Ba nhóm thông tin cần lưu

| Nhóm | Giá trị tiêu biểu | Nguồn tin cậy |
| --- | --- | --- |
| **Danh tính dịch vụ** | Service ID, owner, lifecycle, repo URL | Catalog + identity/registry của tổ chức |
| **Nguồn khởi tạo** | Template ID, template version, thời điểm tạo, operation ID | Audit/scaffolder và metadata không nhạy cảm |
| **Phụ thuộc hiện tại** | Version CI workflow, SDK, chart/module, base image | File khai báo thực tế, lockfile, digest và inventory |

Có thể sinh file metadata tối thiểu:

~~~yaml
# template.lock.yaml - schema nội bộ minh họa, không phải chuẩn Backstage
template:
  id: node-http-service
  version: 2.1.0
  createdBy: internal-developer-platform
service:
  canonicalName: orders-api
  ownerRef: group:default/team-checkout
~~~

File đó chỉ nói **đã tạo từ template nào**. Khi đội ứng dụng nâng CI, SDK hoặc module IaC, phiên bản đang dùng phải được lấy từ **tham chiếu hiện hành** trong workflow, manifest, dependency lockfile hoặc hệ thống triển khai; không coi `template.lock.yaml` là bằng chứng về trạng thái runtime.

### Kiểm tra nhất quán metadata

Sau khi tạo repo, platform nên xác minh repo URL, catalog ref và owner là những giá trị được nhà cung cấp trả về thật. Về sau, quá trình inventory định kỳ có thể phát hiện:

- Catalog ghi một owner nhưng Git permission đã chuyển sang nhóm khác.
- Repo đã archived hoặc xóa nhưng catalog vẫn báo `production`.
- Workflow/SDK tham chiếu bản hết hỗ trợ.
- Manifest khai báo chart bản mới, trong khi cluster vẫn dùng release cũ.
- Template version đã lưu khác version dependency hiện hành — **điều này bình thường**, không mặc định là lỗi.

Phân biệt **configuration drift** (trạng thái triển khai khác trạng thái mong muốn), **version lag** (chưa nâng thành phần) và **intentional customization** (thay đổi chủ đích). Ba tình huống có cách xử lý khác nhau.

## 5. Phân loại sự kiện làm phát sinh trách nhiệm cập nhật

Không phải mọi thay đổi đều có cùng mức khẩn cấp hoặc người xử lý.

| Sự kiện | Việc cần làm | Owner thực hiện | Bên phối hợp |
| --- | --- | --- | --- |
| Template ra phiên bản mới | Cập nhật template registry, changelog, migration guide | Platform | Nhóm sử dụng template |
| Reusable workflow sửa lỗi | Phát hành phiên bản/pin mới, đề xuất PR các repo dùng bản cũ | Platform | Service owners xác minh CI |
| SDK telemetry nâng major | Xác định breaking change, chạy contract test, mở PR theo nhóm | Platform/SDK owner | Service owners |
| Dependency ứng dụng có CVE | Đánh giá ảnh hưởng, nâng version, test và phát hành | Service owner | Security/platform tùy phạm vi |
| Base image nền tảng có CVE | Đưa image an toàn và hướng dẫn rebuild | Platform/image owner | Service owners redeploy |
| Policy mới cho production | Công bố thời hạn, kiểm tra mức ảnh hưởng và enforcement | Policy authority + platform | Service owners/SRE |
| Thay cấu hình riêng cho dịch vụ | Chỉnh repo và review theo quy trình của đội | Service owner | Platform khi phụ thuộc chuẩn |
| Thay đổi API runtime dùng chung | Bảo đảm tương thích và rollout canary | Platform API owner | Consumers và SRE |
| Owner team thay đổi | Cập nhật catalog, quyền repo, tài nguyên, lịch trực | Chủ sở hữu cũ/mới qua quy trình chuyển giao | Platform/identity |
| Dừng dịch vụ | Thông báo phụ thuộc, gỡ traffic, archive, thu hồi tài nguyên/secret | Service owner | Platform, Security, SRE |

Mỗi sự kiện nên có **trigger, mức độ ưu tiên, deadline theo chính sách, kênh thông báo, người duyệt và bằng chứng hoàn tất**. Không nên dùng một cron cập nhật mọi dependency hàng đêm mà không phân biệt production, API compatibility và quyền thay đổi.

## 6. Chọn cách phân phối cập nhật sau khởi tạo

Đội nền tảng có thể dùng nhiều cơ chế, tùy bản chất thành phần.

| Cách cập nhật | Phù hợp với | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Chỉ cập nhật template nguồn** | Dịch vụ tạo mới, tài liệu mẫu | Không xáo trộn repo đang chạy | Repo cũ không nhận bản sửa |
| **Reusable component có version** | CI workflow, SDK, Helm/Terraform module | Cùng một nguồn, có thể nâng theo cohort | Cần inventory và PR/version pin |
| **Pull request tự động** | Dependency, workflow ref, file chuẩn | Owner xem diff và chạy kiểm định | Có thể conflict với custom code |
| **Codemod/migration script** | Đổi API, layout hoặc tên field | Áp dụng thay đổi lặp lại có cấu trúc | Cần test sâu và review |
| **Chính sách tập trung** | IAM, quota, admission, repository ruleset | Enforce tại nơi tài nguyên được cấp hoặc sử dụng | Ảnh hưởng diện rộng; cần rollout/ngoại lệ |
| **Runtime service rollout** | Secret, identity, policy, telemetry backend | Người dùng không quản lý bản cài | Rủi ro lỗi tập trung, đòi SLO và tương thích |
| **Thông báo + migration thủ công** | Breaking change phức tạp, dịch vụ đặc thù | Owner kiểm soát chi tiết | Dễ chậm và lệch chuẩn |

**Quyết định quan trọng:** cập nhật cần **chỉ cung cấp đề xuất**, **tự merge trong phạm vi được phê duyệt**, hay **enforce tại điểm kiểm soát**? Quyền này phải được xác định trước trong chính sách tổ chức và quyền của repository. Không được suy từ việc platform sở hữu template rằng platform mặc nhiên được merge hoặc deploy ứng dụng.

### Một quy tắc chọn đơn giản

- Nếu bản thay đổi **tác động hành vi ứng dụng**, ưu tiên PR cho service owner review, test và quyết định release.
- Nếu bản thay đổi **là chính sách bắt buộc**, thực thi tại control plane/provider, thông báo và có luồng ngoại lệ rõ.
- Nếu bản thay đổi **thuộc runtime platform service**, provider phải đảm bảo hợp đồng tương thích, thử nghiệm canary và rollback.
- Nếu bản thay đổi **chỉ thay bộ khung tạo mới**, phát hành template version mới và quyết định riêng có nên phát migration PR cho repo cũ.

## 7. Versioning, hỗ trợ tương thích và nghĩa vụ cập nhật

Để trách nhiệm không trở thành lời hứa mơ hồ, mỗi component được tham chiếu cần có **hợp đồng hỗ trợ có phiên bản**.

### Những thông tin nên được công bố

1. **Component ID và owner:** workflow `node-ci` do đội nào phát hành và hỗ trợ?
2. **Versioning scheme:** Git commit SHA/tag được bảo vệ, package SemVer, module version hay API version.
3. **Compatibility matrix:** runtime, template, provider và phiên bản nào đã được kiểm thử.
4. **Support window:** phiên bản nào được hỗ trợ, thời hạn deprecation và cách nâng.
5. **Change log:** thay đổi hành vi, lỗi đã sửa, security impact và migration steps.
6. **Rollback:** cách quay lại version trước, dữ liệu/infra có cần rollback riêng không?
7. **Escalation:** ai phản hồi nếu upgrade fail và thời hạn hỗ trợ kỳ vọng.

Ví dụ ma trận tương thích **minh họa**:

| Đối tượng | Bản hiện tại | Bản đề xuất | Điều kiện nâng |
| --- | --- | --- | --- |
| Template `node-http-service` | 2.1.0 | 2.2.0 | Chỉ áp dụng cho repo mới; repo cũ cần migration PR nếu có thay đổi liên quan |
| Workflow `node-ci` | 3.2.1 | 3.3.0 | CI xanh với Node/toolchain mà repo dùng |
| SDK `telemetry-node` | 1.4.2 | 1.5.0 | Contract, trace/log format và resource use đạt |
| Terraform module `kubernetes-service` | 4.1.0 | 4.2.0 | `plan` không gây thay đổi ngoài dự kiến; có phê duyệt môi trường |
| Platform API `provisioning/v1` | v1 | v1 vẫn tương thích | Contract test, canary, timeout/retry được quan sát |

**SemVer** hữu ích để truyền tải cam kết tương thích, nhưng không thay kiểm thử hành vi. Một bản patch SDK có thể đổi độ trễ hoặc cách ghi log. Với IaC, nâng minor có thể thay tài nguyên thực tế dù API inputs không đổi; luôn đánh giá plan/diff.

### Pin hay tự lấy phiên bản mới?

Pin commit SHA hoặc digest giúp tái lập; nhược điểm là có thể bỏ lỡ bản vá. Tham chiếu nhánh `main` hoặc tag có thể dịch chuyển giảm độ trễ cập nhật nhưng tăng phạm vi ảnh hưởng sự cố. Với CI, module và artifact sản xuất, nên có **ref cố định được duyệt và bot đề xuất nâng cấp theo lịch/độ khẩn**. Khi cần rollout trung tâm, phải ghi nhận quyền quyết định, kiểm thử tương thích và phương án rollback.

## 8. Quy trình nâng cấp sau khi dự án đã tồn tại

Một quy trình chung cần kết nối đội phát hành component với người sở hữu repository, không phụ thuộc việc họ nhớ kiểm tra changelog.

~~~mermaid
sequenceDiagram
    participant P as Platform / Component owner
    participant I as Inventory / Bot
    participant O as Application owner
    participant C as Service CI / Policy
    participant D as Deployment
    P->>I: Publish version, compatibility, advisory
    I->>I: Tìm repo đang dùng version liên quan
    I->>O: Mở PR với diff + hướng dẫn nâng cấp
    O->>C: Review, chạy test và policy
    C-->>O: Kết quả kiểm định
    O->>O: Phê duyệt merge theo quyền repo
    O->>D: Deploy theo release policy
    D-->>I: Ghi nhận version/runtime outcome
    I-->>P: Báo cáo adoption và lỗi còn tồn
~~~

### Từng bước cần thực hiện

**Bước 1 — Phát hiện.** Nguồn version mới có thể là release feed, security advisory, thay đổi policy hoặc incident. Inventory xác định repo nào thực sự dùng artifact/version liên quan, không đơn thuần dựa vào template gốc.

**Bước 2 — Phân loại tác động.** Đánh giá security, compatibility, độ khẩn, nhóm môi trường và quyền thay đổi. Có thể ưu tiên repo production đang phơi nhiễm trước, nhưng cần dữ liệu chứ không đoán theo tên repo.

**Bước 3 — Đề xuất thay đổi.** Bot mở PR thay phiên bản/lockfile hoặc chạy codemod có phạm vi hẹp. PR nên có lý do, phiên bản cũ/mới, diff, changelog, ảnh hưởng, kiểm thử đã chạy, cách rollback và deadline (nếu có).

**Bước 4 — Kiểm định.** CI chạy unit/integration, policy, security, build và smoke test. Với SDK, xem metrics/log sau canary. Với Terraform/Helm, đưa plan/diff cho người được ủy quyền đánh giá.

**Bước 5 — Review và phê duyệt.** Service owner chịu trách nhiệm với hành vi ứng dụng. Platform owner hỗ trợ contract; Security tham gia nếu là ngoại lệ hoặc cập nhật rủi ro cao. Automation chỉ được auto-merge khi quyền và chính sách hiện hành cho phép.

**Bước 6 — Triển khai theo cohort.** Có thể canary một số repo hoặc môi trường trước, theo dõi lỗi, độ trễ, health và tài nguyên. Không đồng loạt deploy tất cả ứng dụng chỉ vì PR update đã merge.

**Bước 7 — Ghi nhận và đóng.** Inventory xác nhận version trong source và **version đang chạy** (khi cần), cập nhật trạng thái PR/advisory và các ngoại lệ chưa xử lý.

**Bước 8 — Khôi phục nếu lỗi.** Với code/CI có thể revert commit và deploy artifact trước; với database schema hoặc IaC thay đổi trạng thái, rollback có thể không đơn giản, cần kế hoạch và thao tác được phê duyệt.

### Nội dung PR nâng cấp hữu ích

~~~markdown
## Update platform-node-ci: 3.2.1 → 3.3.0

**Lý do:** bổ sung kiểm tra dependency và sửa lỗi cache trên Node 22.

**Phạm vi:** thay revision reusable workflow tại .github/workflows/ci.yml.

**Kiểm định:** generated-project build, unit test, workflow policy và
kiểm tra quyền token đều đạt trong CI của nhánh PR.

**Ảnh hưởng:** không thay business code; chưa bao gồm deploy production.

**Rollback:** revert PR để dùng revision đã pin trước đó.

**Owner:** team-checkout; hỗ trợ component: platform-team.
~~~

Ví dụ là một đề xuất có thể review, không phải kết quả CI thật của repository nào.

## 9. Vai trò của automation: tạo đề xuất, phát hiện drift và theo dõi deadline

Không cần kiểm kê thủ công từng repository khi tổ chức có nhiều dịch vụ. IDP có thể vận hành các bot hoặc workflow định kỳ để:

- Thu thập inventory ref của CI workflow, SDK, base image, chart/module, policy schema.
- Phát hiện version lỗi thời, CVE liên quan, contract không còn được hỗ trợ.
- Tự mở PR nâng các thành phần đủ điều kiện, không ghi đè customization của đội ứng dụng.
- Gắn reviewer đúng owner theo catalog và kiểm tra quyền Git.
- Chạy thử nghiệm trên repository đại diện hoặc tạo migration preview.
- Nhắc deadline, tổng hợp trường hợp còn mở và escalation theo chính sách.
- Đánh dấu ngoại lệ có người duyệt, lý do và ngày hết hạn.
- Đo thời gian từ release/advisory đến adoption hoặc remediation thành công.

### Tránh tạo nguồn sự thật thứ hai dễ lệch

Nếu inventory lưu version SDK bằng một database riêng, còn repository đã cập nhật lockfile nhưng crawler chưa chạy, hai bên sẽ tạm khác nhau. Cần ghi **thời điểm thu thập**, đường dẫn nguồn và trạng thái “chưa xác minh” khi dữ liệu cũ. Với runtime, trạng thái deployment mới là bằng chứng cho version đang chạy, thay vì chỉ nhìn branch chính.

### Đặc tả dữ liệu inventory minh họa

~~~json
{
  "catalogRef": "component:default/orders-api",
  "repository": "example-org/orders-api",
  "owner": "group:default/team-checkout",
  "template": {"id": "node-http-service", "createdWith": "2.1.0"},
  "dependencies": [
    {"id": "node-ci", "version": "3.2.1", "source": ".github/workflows/ci.yml"},
    {"id": "telemetry-node", "version": "1.4.2", "source": "package-lock.json"}
  ],
  "observedAt": "2026-12-01T09:00:00Z"
}
~~~

Đây là schema **tự thiết kế cho ví dụ**, không phải chuẩn của Backstage hay GitHub. Trong triển khai thật, thông tin Git ref có thể được pin theo SHA và cần resolver sang release tương ứng; đừng ghi version suy đoán nếu không có mapping tin cậy.

## 10. Trách nhiệm khi có cập nhật bảo mật khẩn cấp

Đây là tình huống dễ làm lộ những lỗ hổng trong hợp đồng ownership. Giả sử một image nền tảng hoặc SDK logging có lỗ hổng nghiêm trọng. Đội nền tảng có thể phát hành bản vá nhưng **không thể giả định tất cả repo sẽ cập nhật và deploy ngay**.

### Quy trình phối hợp

1. **Xác nhận phạm vi:** component/version nào thực sự bị ảnh hưởng, hệ thống nào dùng nó, đường tấn công và mức phơi nhiễm. Security đưa mức độ ưu tiên theo quy trình hiện hành.
2. **Chuẩn bị fix/mitigation:** component owner cung cấp phiên bản an toàn, workaround, điều kiện tương thích và kiểm thử; có thể cần biện pháp tạm thời ở lớp policy/network.
3. **Xác định owner và thông báo:** inventory liên kết repo với người chịu trách nhiệm và đội vận hành; thông báo thời hạn xử lý theo phân loại rủi ro đã được tổ chức phê duyệt.
4. **Đề xuất PR có kiểm định:** cập nhật dependency, workflow hay base image; test và build lại artifact; kiểm tra không còn dùng component lỗi trong dependency tree và runtime.
5. **Rollout/rà soát:** service owner triển khai theo quy trình môi trường; platform/security theo dõi adoption và kết quả xác minh. Với shared runtime platform, platform canary/rollback ở phía provider.
6. **Escalation hoặc ngoại lệ:** nếu chưa nâng được, đánh giá mitigation, người chấp thuận rủi ro, giới hạn thời gian và deadline mới; không tự đánh dấu “đã vá” chỉ vì PR đã tạo.

### “Có PR” khác “đã giảm rủi ro”

| Bằng chứng | Khẳng định hợp lý |
| --- | --- |
| Platform đã publish bản vá | Bản sửa sẵn sàng cho consumers |
| Bot đã tạo PR | Consumer đã được đề xuất cập nhật |
| PR merge | Branch ứng dụng chứa version mới |
| CI build artifact thành công | Artifact mới đã qua một phần kiểm định |
| Deployment dùng digest/version đã sửa | Môi trường cụ thể đã chạy bản mới |
| Scan và kiểm tra thực tế xác nhận | Rủi ro đã được giải quyết trong phạm vi kiểm tra |

Trong tình huống khẩn, tổ chức có thể có quyền điều phối thay đổi bắt buộc hoặc tạm chặn triển khai/traffic theo chính sách; nhưng phạm vi quyền, phê duyệt và audit phải được xác định từ trước, không suy ra ngẫu nhiên từ quyền truy cập Git của platform.

## 11. Xử lý lỗi của shared component: trách nhiệm chồng lấn nhưng không mơ hồ

Một reusable workflow bị lỗi có thể làm hàng trăm CI pipeline thất bại. Một API nền tảng thay đổi không tương thích có thể ảnh hưởng cả những dịch vụ không thay đổi source code. Một service mới sinh bị lỗi template có thể chỉ lộ ra khi chạy lần đầu.

### Phân loại nguồn sự cố

| Triệu chứng | Owner chính để khắc phục nguồn lỗi | Việc của service owner |
| --- | --- | --- |
| Template mới sinh thiếu file build | Platform/template owner | Báo lỗi với template/version và reproduction |
| Reusable CI workflow bản mới fail hàng loạt | Workflow owner | Pin/revert ref nếu được phép, báo ảnh hưởng tới service |
| SDK telemetry dùng nhiều nơi gây tăng CPU | SDK/platform owner | Tạm rollback SDK/deploy, theo dõi hiệu năng |
| Business route trả sai dữ liệu | Application owner | Điều tra, sửa và triển khai |
| API cấp tài nguyên hoặc secret manager outage | Platform service owner | Giảm ảnh hưởng theo runbook, báo incident |
| Catalog owner/group không khớp thực tế | Service owner + identity/catalog owner | Xác thực quyền và phối hợp sửa metadata |
| Admission mới từ chối workload hợp lệ | Policy owner + platform enforcement owner | Cung cấp manifest, tác động và đề xuất ngoại lệ |

Không mặc định quy mọi lỗi xuất hiện trong repo ứng dụng về service owner hoặc mọi sự cố có tên “platform” về đội nền tảng. **Nguồn lỗi và phạm vi trách nhiệm khác với người nhìn thấy cảnh báo đầu tiên.**

### Quy trình phối hợp incident

~~~mermaid
flowchart TD
    A[Phát hiện lỗi CI / runtime] --> B[Thu thập owner, version, impact]
    B --> C{Nguồn lỗi nằm ở đâu?}
    C -->|Business code| D[Application team xử lý]
    C -->|Shared component| E[Platform component owner xử lý]
    C -->|Policy/provider| F[Control plane / Security / SRE phối hợp]
    D --> G[Mitigation, test, rollout]
    E --> G
    F --> G
    G --> H[Readback và xác nhận phục hồi]
    H --> I[Postmortem + update template/contract]
~~~

Tài liệu xử lý sự cố cần chỉ rõ cách cung cấp **template version, component version, operation ID, commit SHA, CI run, catalog ref và môi trường**. Log phải được làm sạch secret và dữ liệu nhạy cảm trước khi chia sẻ.

## 12. Drift, tùy chỉnh có chủ đích và quyền tự chủ của đội ứng dụng

Sau khi tạo repo, đội sản phẩm thường sẽ chỉnh pipeline, cấu trúc app, timeout, probe hoặc tài liệu cho phù hợp nhu cầu. Một hệ thống cập nhật không được coi mọi khác biệt với skeleton mới là lỗi.

### Ba loại khác biệt

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| **Drift không chủ đích** | CI bỏ rule bắt buộc do copy file cũ | Gửi PR sửa và enforce ở Git host/policy |
| **Tùy chỉnh được hỗ trợ** | Worker thêm job integration test riêng | Giữ phần tùy chỉnh, chỉ nâng component liên quan |
| **Ngoại lệ được phê duyệt** | Workload đặc biệt cần giới hạn khác mặc định | Ghi rõ người duyệt, lý do, phạm vi, ngày hết hạn |

Đội nền tảng nên xác định **extension points** ngay từ khi thiết kế template: thư mục test riêng, flags được kiểm soát, values schema, job bổ sung hoặc interface plugin. Nhờ vậy, người dùng mở rộng mà không phải fork toàn bộ workflow/module chung.

### Drift detection không đồng nghĩa tự ghi đè

Công cụ có thể so sánh repository với policy hiện hành và mở PR; nhưng việc tự áp bản mới lên code local có thể xóa tùy chỉnh và phá ứng dụng. Một cập nhật được thiết kế tốt nên:

- Chỉ sửa các file/khối mã mà automation có hợp đồng sở hữu.
- Cung cấp diff rõ, giữ lịch sử và chú thích conflict.
- Phát hiện source đã sửa thủ công và chuyển sang review nếu không thể merge an toàn.
- Có cơ chế từ chối với lý do hợp lệ hoặc yêu cầu ngoại lệ có thời hạn.
- Xác minh bằng test, không chỉ so snapshot với template mới.

Đối với policy bắt buộc, enforcement nên nằm ở **điểm kiểm soát thực tế** (ví dụ quyền repo, provider admission), thay vì tin rằng một đoạn YAML trong repository không bao giờ bị sửa.

## 13. Thay owner, chuyển hệ thống, archive và ngừng dịch vụ

Trách nhiệm cập nhật kéo dài qua cả thay đổi tổ chức. Khi đội Checkout chia tách, `orders-api` có thể được chuyển cho một đội khác; cập nhật catalog là cần thiết nhưng **chưa đủ**.

### Checklist chuyển giao owner

1. Xác nhận đội nhận đã chấp thuận trách nhiệm với ứng dụng, dữ liệu, cảnh báo và chi phí.
2. Cập nhật owner trong catalog và nguồn identity/group; kiểm tra entity tồn tại.
3. Chuyển quyền repository, CODEOWNERS, branch review rules và quyền CI/CD theo cơ chế được duyệt.
4. Cập nhật quyền hạ tầng, secret manager, registry, cloud roles và cost attribution.
5. Cập nhật on-call, dashboard, runbook, contact route, lịch release và escalation.
6. Chuyển giao backlog nâng cấp, lỗ hổng đang mở, ngoại lệ và migration đang thực hiện.
7. Kiểm tra lại quyền truy cập thực tế; thu hồi quyền không còn cần thiết sau khi bàn giao.

### Khi ngừng dịch vụ

Đội sở hữu quyết định thời điểm ngừng theo nhu cầu sản phẩm và tác động đến consumers; các đội nền tảng giúp gỡ đăng ký, môi trường và tài nguyên trong phạm vi quyền.

| Giai đoạn | Công việc | Điều phải xác minh |
| --- | --- | --- |
| `deprecated` | Cảnh báo consumers, đề xuất đường thay thế | Phụ thuộc được biết và truyền thông |
| Ngừng traffic | Điều phối route/DNS, quan sát và rollback | Không còn request quan trọng bị bỏ rơi |
| Ngừng deploy/CI | Đóng quyền phát hành theo chính sách | Không còn deployment tự phát sinh |
| Thu hồi secrets/permissions | Gỡ credential, service account, IAM | Không ảnh hưởng dịch vụ khác dùng chung |
| Lưu trữ/xóa dữ liệu | Theo chính sách retention, backup, pháp lý | Có quyền phê duyệt và audit |
| Archive repo/catalog | Cập nhật lifecycle hoặc xóa entity phù hợp | Catalog và inventory không còn báo dịch vụ active |

Không tự động xóa tài nguyên chỉ vì catalog gắn `deprecated`. Trạng thái này là tín hiệu vòng đời; cần quy trình decommission riêng có kiểm tra dữ liệu, dependency và quyền xóa.

## 14. Chuẩn hóa hợp đồng hỗ trợ bằng các artifact có thể dùng ngay

Một IDP nên công bố cho người tạo dịch vụ **ai chịu trách nhiệm về cái gì ngay lúc handoff**. Hợp đồng có thể nằm trong portal, trang hướng dẫn hoặc chính README của repository.

### Ví dụ bảng hỗ trợ trong README

~~~markdown
## Ownership và hỗ trợ

- Service: orders-api
- Owner: group:default/team-checkout
- Repo: https://github.com/example-org/orders-api
- Template nguồn: node-http-service@2.1.0

Đội ứng dụng duy trì business code, test, cấu hình và triển khai của dịch vụ.
Đội nền tảng duy trì template, workflow CI và module được dùng chung.

### Khi cần cập nhật
1. Theo dõi pull request nâng component từ bot nền tảng.
2. Review diff, chạy test và kiểm tra plan/deployment nếu liên quan.
3. Merge và release theo quyền môi trường.
4. Xác minh trạng thái thực tế, cập nhật runbook nếu cần.

### Khi có sự cố
- Lỗi ứng dụng: theo runbook của service owner.
- Lỗi component chung: xem service catalog của component và kênh hỗ trợ platform.
- Ngoại lệ policy: dùng quy trình phê duyệt rủi ro của tổ chức.
~~~

Địa chỉ Git, phiên bản và tên đội trên chỉ là ví dụ; template phải render dữ liệu thật và chỉ đưa **kênh hỗ trợ có thể tra cứu** khi đã được tổ chức cung cấp. Không tự tạo email, đường dẫn incident hoặc lịch trực mà chưa xác minh.

### Mẫu thông tin cho một shared component

~~~yaml
# platform-component-contract.yaml - ví dụ schema NỘI BỘ
componentId: node-ci
ownerRef: group:default/platform-team
distribution: github-reusable-workflow
versionPolicy: pinned-commit
supportedMajor: 3
upgradeMode: pull-request
compatibility:
  nodeMajor: [20, 22]
support:
  releaseNotes: "Xem tài liệu catalog của component"
  escalation: "Tra cứu thông tin hỗ trợ trong service catalog"
~~~

Schema trên chỉ là **đặc tả minh họa**, không phải schema chuẩn được GitHub, Backstage hoặc một registry cụ thể nhận tự động. Nếu sử dụng thật, tổ chức cần định nghĩa nơi lưu, schema validation, quyền sửa và cơ chế đồng bộ thông tin này với ref thực tế.

## 15. Đo lường trách nhiệm và chất lượng cập nhật

Đội nền tảng không thể chỉ đo **số lần tạo repo**. Giá trị của IDP còn thể hiện ở khả năng giữ cho nhiều dịch vụ sử dụng golden path được nâng cấp an toàn, kịp thời và ít gián đoạn.

| Chỉ số | Cách đo | Chủ thể nên theo dõi |
| --- | --- | --- |
| Owner coverage | % service có owner hợp lệ và kênh hỗ trợ | Platform + service catalog owner |
| Dependency inventory coverage | % repo truy xuất được version component đang dùng | Platform |
| Time to upgrade | Từ phát hành component đến PR merge và version chạy thực tế | Component + application owners |
| Security remediation time | Từ advisory đến môi trường liên quan đã được xác minh sửa | Security + owners |
| Upgrade PR success rate | % PR nâng version vượt CI/policy trên lần đầu | Platform/component owners |
| Migration backlog | Repo đang dùng version hết hỗ trợ theo mức độ rủi ro | Platform + engineering leads |
| Exception age | Ngoại lệ còn hiệu lực/hết hạn và thời gian xử lý | Policy owner |
| Post-upgrade incidents | Sự cố hoặc rollback sau nâng component | Platform + app/SRE |
| Ownership transfer lead time | Thời gian từ yêu cầu chuyển owner đến quyền/catalog nhất quán | Identity/catalog + app owners |
| Developer friction | Ticket/100 lần nâng cấp và đánh giá trải nghiệm | Platform product owner |

Các chỉ số cần tách **repo tạo mới**, **repo đang hoạt động**, **version mã nguồn** và **version runtime**. Đếm một PR đã mở như một bản nâng cấp hoàn tất sẽ làm đẹp dữ liệu sai. Với thông tin security, mức độ hiển thị dashboard nên theo quyền và tránh lộ chi tiết phơi nhiễm không cần thiết.

### Diễn giải một tình huống

Nếu bot tạo PR cho 95% repo nhưng chỉ 35% được merge trong thời hạn, nguyên nhân có thể là PR gây conflict, thiếu reviewer, CI không ổn định hoặc thay đổi API quá khó. Cải thiện cần tập trung vào migration tool, hợp đồng tương thích, lịch release và ownership chứ không chỉ tăng tần suất nhắc nhở.

Nếu các repo nâng ref CI nhanh nhưng build lỗi sau mỗi lần update, có thể shared workflow thiếu consumer contract test hoặc versioning không đúng cam kết. Đây là trách nhiệm chất lượng sản phẩm nền tảng, cần sửa tại nguồn và tăng canary coverage.

## 16. Tình huống thực hành: cập nhật `orders-api` sau sáu tháng

**Bối cảnh:** `orders-api` do `team-checkout` tạo từ `node-http-service@2.1.0`. Repo đang dùng reusable workflow `node-ci@3.2.1`, telemetry SDK `1.4.2` và module Kubernetes `4.1.0`. Platform phát hành template `2.2.0` cùng phiên bản CI mới. Security cũng công bố một yêu cầu nâng base image trong thời hạn do chính sách nội bộ đặt ra.

### Quyết định và hành động của từng bên

**1. Platform phát hành:** đội nền tảng kiểm thử template `2.2.0` với các fixture, ghi changelog, công bố version mới và biết rõ repo cũ **không được render lại**. Workflow `node-ci` mới có ref bất biến và release note.

**2. Inventory tìm đối tượng liên quan:** bot tra catalog để xác định owner, đọc ref workflow/lockfile hiện hành và lọc repo cần nâng. Các repo không dùng component bị ảnh hưởng không bị tạo PR vô ích.

**3. Bot tạo hai PR có phạm vi rõ:** một PR cập nhật workflow CI, một PR nâng base image/dependency cùng các file lock liên quan. Mỗi PR chứa diff, lý do, kiểm thử và cách revert. Nếu thay module IaC, PR kèm plan có thể review và yêu cầu phê duyệt môi trường.

**4. Đội Checkout xác minh:** owner review, chạy tests/CI, đánh giá ảnh hưởng đến hành vi dịch vụ. Đối với bản vá có yêu cầu thời hạn, cập nhật theo ưu tiên được công bố; nếu chưa thể nâng, xin ngoại lệ có người phê duyệt và mitigation thích hợp.

**5. Đội Checkout triển khai:** release pipeline áp dụng đúng quyền, image theo digest/version đã kiểm tra. SRE/owner theo dõi health, error rate, latency và telemetry sau canary.

**6. Inventory đóng vòng lặp:** hệ thống ghi nhận ref mới trong Git và version triển khai, đối chiếu với yêu cầu bảo mật; trạng thái được đánh dấu hoàn tất **sau khi xác nhận môi trường liên quan đã sửa**, không chỉ sau khi PR merge.

**7. Tình huống rollback:** nếu CI mới làm build lỗi, Checkout có thể revert ref và thông báo platform. Nếu base image mới gây lỗi runtime, đội vận hành rollback artifact theo quy trình và mở incident/PR sửa, đồng thời theo dõi thời hạn remediation.

### Bài tập thiết kế ownership

Hãy lập hợp đồng cho một template mới tạo **background worker** có queue, retry và autoscaling, trả lời:

1. Ai duy trì đoạn code xử lý message và ai duy trì package retry/backoff chung?
2. Ai được đổi consumer concurrency, queue policy và quyền truy cập secret?
3. Khi SDK telemetry mới gây tăng CPU ở 20 worker, ai xử lý nguồn lỗi, ai rollback từng dịch vụ?
4. Nếu SRE đặt policy bắt buộc không chạy worker với quyền root, việc thực thi nên ở CI, admission hay cả hai?
5. Khi worker đổi owner, cần cập nhật metadata, quyền, cảnh báo và backlog nâng cấp nào?
6. Khi một phiên bản module queue hết hỗ trợ, hệ thống chứng minh đã migrate hết consumers bằng cách nào?

Một câu trả lời tốt sẽ liệt kê **owner quyết định cuối cùng**, **người thực hiện**, **nguồn sự thật**, **điểm thực thi policy**, **bằng chứng hoàn tất** và **đường xử lý ngoại lệ**.

### Checklist nghiệm thu hợp đồng sau khởi tạo

- [ ] Template ghi rõ phần sinh một lần, dependency pin và runtime service dùng chung.
- [ ] Handoff có service owner, component owners, support route và người có quyền approve thay đổi.
- [ ] Catalog và identity được dùng để xác minh ownership; CODEOWNERS và quyền repo phù hợp.
- [ ] Có inventory template version, component refs hiện hành và runtime version khi cần.
- [ ] Mỗi component có contract, compatibility matrix, changelog, support window và phương án rollback.
- [ ] Có cơ chế cập nhật thích hợp: template release, PR, module version, policy hoặc runtime rollout.
- [ ] Cập nhật ứng dụng được kiểm thử, review và triển khai theo quyền; không ghi đè tùy chỉnh hợp lệ.
- [ ] Cập nhật security có triage, deadline, owner, mitigation và bằng chứng remediation.
- [ ] Có quy trình tiếp nhận sự cố shared component và cách escalation giữa platform và service owner.
- [ ] Có quy trình chuyển owner, deprecate, archive và thu hồi tài nguyên/dữ liệu an toàn.
- [ ] Đo adoption, upgrade lead time, exception age, rollback và trải nghiệm developer.

Một project template có giá trị dài hạn khi **trách nhiệm không kết thúc tại nút “Create service”**. Trong IDP, đội nền tảng tiếp tục duy trì golden path, phát hành các năng lực dùng chung và giúp nâng cấp có kiểm soát; đội sản phẩm tiếp tục sở hữu sự an toàn, hành vi và vòng đời của dịch vụ cụ thể. Hợp đồng rõ, inventory đúng và quy trình cập nhật có kiểm chứng sẽ giữ được cả tính tự chủ của lập trình viên lẫn chuẩn vận hành chung khi hệ thống phát triển.
