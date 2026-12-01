# Quản lý cập nhật, bản vá và ngừng dùng thành phần có rủi ro

## 1. Vì sao cần quản lý vòng đời thành phần?

Một dịch vụ được tạo từ nhiều thành phần: thư viện trực tiếp và bắc cầu, runtime, hệ điều hành, base image, compiler, build tool, CI action, plugin, provider hạ tầng và agent vận hành. Mỗi thành phần có vòng đời riêng. Nhà cung cấp có thể phát hành bản vá bảo mật, thay đổi phiên bản được hỗ trợ hoặc thông báo kết thúc hỗ trợ. Nếu đội phát triển không biết thành phần nào đang được sử dụng và ai chịu trách nhiệm cập nhật, lỗ hổng có thể tồn tại lâu sau khi đã có bản sửa.

Internal Developer Platform (IDP) có thể giảm công việc này bằng cách duy trì inventory thành phần, tạo cảnh báo và pull request cập nhật, cung cấp base image đã vá, kiểm tra policy trong CI/CD và theo dõi các thành phần sắp hết vòng đời. Tuy nhiên, quyết định nâng cấp cần xét khả năng tương thích, mức độ phơi nhiễm, tác động nghiệp vụ và cách triển khai an toàn.

Quản lý cập nhật, bản vá và ngừng dùng thành phần có rủi ro là một vòng đời liên tục gồm: nhận diện, đánh giá, ưu tiên, cập nhật, kiểm thử, phát hành, xác minh và loại bỏ thành phần không còn phù hợp. Mục tiêu là giảm thời gian phơi nhiễm trước rủi ro trong khi giữ phần mềm có thể tái tạo và vận hành ổn định.

Trong module DEVOPS_INTERNAL_DEVELOPER_PLATFORM, IDP nên biến các bước lặp lại thành capability dùng chung. Service owner vẫn chịu trách nhiệm về dependency và ứng dụng của mình; đội nền tảng quản lý catalog, nguồn cập nhật được tin cậy, guardrails, pipeline và bằng chứng trạng thái.

## 2. Phân biệt update, patch, upgrade và retirement

Các thuật ngữ này thường được dùng thay thế nhau nhưng có phạm vi khác nhau.

| Hành động | Ý nghĩa | Ví dụ | Điều cần xem xét |
|---|---|---|---|
| Update | Cập nhật thành phần lên phiên bản mới hơn trong cùng dòng hoặc phạm vi tương thích | Cập nhật patch release của thư viện | Tương thích API, lockfile và kết quả kiểm thử |
| Patch | Áp dụng thay đổi nhằm sửa lỗi, đặc biệt là lỗi bảo mật hoặc độ ổn định | Cập nhật package có CVE đã được khắc phục | Mức độ khẩn cấp, phạm vi bị ảnh hưởng và fix availability |
| Upgrade | Chuyển sang phiên bản lớn hoặc dòng hỗ trợ mới | Nâng runtime lên major version mới | Breaking changes, migration và thời gian chuyển đổi |
| Replace | Thay thế thành phần bằng sản phẩm hoặc thư viện khác | Thay thư viện không còn được duy trì | API migration, dữ liệu, hiệu năng và ownership |
| Retire/decommission | Ngừng sử dụng và loại bỏ thành phần | Xóa runtime cũ hoặc CI action không còn được hỗ trợ | Consumer còn tồn tại, dữ liệu, credential và dependency |

Một bản vá bảo mật có thể chỉ thay đổi patch version nhưng vẫn gây thay đổi hành vi. Ngược lại, một upgrade lớn có thể cần thiết vì nhánh hiện tại đã hết hỗ trợ dù chưa có lỗ hổng đang bị khai thác. Không nên chỉ nhìn số phiên bản để quyết định mức ưu tiên.

## 3. Inventory thành phần là nền tảng của quản lý rủi ro

Không thể vá hoặc loại bỏ thứ mà tổ chức không biết đang sử dụng ở đâu. Mỗi service cần có inventory thành phần đủ để xác định phiên bản, nguồn, cách sử dụng và owner.

### 3.1. Những gì cần đưa vào inventory

- Dependency trực tiếp và dependency bắc cầu của ứng dụng.
- Runtime và hệ điều hành nền như JDK, Node.js, Python, .NET hoặc libc.
- Container base image, package hệ điều hành và image layer.
- Compiler, build tool, package manager và plugin.
- CI action, runner image, build agent và extension.
- IaC module, provider, Helm chart và deployment controller.
- Sidecar, service mesh proxy, telemetry agent và security agent.
- Third-party binary, SDK, CLI và công cụ được tải trong pipeline.
- Firmware hoặc component hạ tầng nếu nằm trong phạm vi quản lý của đội.

Inventory nên liên kết component với service, repository, artifact, environment và owner. Một thư viện có thể xuất hiện trong nhiều artifact; một base image có thể là nền của hàng trăm dịch vụ. IDP cần cho phép truy vấn ngược từ một component có rủi ro tới tất cả consumer bị ảnh hưởng.

### 3.2. SBOM và các nguồn dữ liệu

Software Bill of Materials (SBOM) là danh sách thành phần trong một artifact hoặc phần mềm. SBOM có thể được tạo trong build và lưu cùng artifact để hỗ trợ truy vết dependency. Các định dạng phổ biến gồm SPDX và CycloneDX; tổ chức nên chọn định dạng phù hợp với scanner và hệ thống downstream.

SBOM cần được liên kết với artifact digest, build provenance và release. Nếu chỉ tạo SBOM từ file khai báo dependency mà không phản ánh artifact thực tế, các thành phần được đóng gói hoặc tải động có thể bị bỏ sót.

Các nguồn inventory có thể gồm:

| Nguồn | Thông tin cung cấp | Giới hạn |
|---|---|---|
| Manifest và lockfile | Dependency khai báo, phiên bản được resolve | Có thể không bao gồm binary hoặc dependency được tải động |
| SBOM của artifact | Thành phần được xác định trong artifact | Phụ thuộc chất lượng công cụ và metadata build |
| Container/image scanner | Package và layer trong image | Không nhất thiết biết package có được thực thi hay không |
| Runtime inventory | Runtime, process, package hoặc image đang chạy | Có thể thiếu thông tin build provenance và dependency không hoạt động |
| CI/CD catalog | Runner, action, plugin và build tool | Cần liên kết với workflow và repository consumer |
| Service catalog | Owner, criticality, environment và dependency | Chỉ chính xác khi owner cập nhật thường xuyên |

Nên kết hợp nhiều nguồn. SBOM cho biết thành phần có trong artifact; runtime telemetry và cấu hình giúp hiểu thành phần nào đang thực sự được sử dụng; service catalog giúp xác định owner và mức độ quan trọng.

### 3.3. Metadata cần thiết

Một component record hữu ích có thể chứa:

- Tên chuẩn, package URL hoặc định danh tương đương.
- Nhà cung cấp, hệ sinh thái và nguồn tải.
- Phiên bản đã resolve và checksum/digest khi phù hợp.
- Artifact/service/repository chứa component.
- Dependency trực tiếp hay bắc cầu.
- License và trạng thái hỗ trợ nếu được quản lý.
- Owner, criticality, môi trường và mức độ phơi nhiễm.
- SBOM reference, build provenance và thời điểm quét gần nhất.
- Trạng thái cập nhật, exception hoặc retirement plan.

Ví dụ record khái niệm:

```yaml
component:
  purl: pkg:maven/com.example/json-parser@4.2.1
  version: 4.2.1
  relationship: transitive
  source: internal-artifact-proxy
  consumer:
    service: order-status-api
    repository: commerce/order-status-api
    environment: production
  owner: team-commerce
  criticality: high
  sbomDigest: sha256:example
  lastScannedAt: "2026-12-01T02:00:00Z"
  lifecycle: supported
```

Đây là ví dụ minh họa, không phải schema bắt buộc. IDP cần bảo đảm component identity ổn định và tránh chỉ dựa vào tên hiển thị vì nhiều package có thể trùng tên ở các registry khác nhau.

## 4. Phát hiện lỗ hổng và đánh giá mức độ rủi ro

Scanner có thể phát hiện component trùng với advisory hoặc vulnerability database. Kết quả cần được triage trước khi quyết định cập nhật vì không phải mọi phát hiện đều có cùng mức rủi ro đối với từng service.

### 4.1. Các tín hiệu cần kết hợp

| Tín hiệu | Câu hỏi | Ý nghĩa |
|---|---|---|
| Severity/CVSS | Tác động kỹ thuật được đánh giá ở mức nào? | Hữu ích để sàng lọc ban đầu, nhưng không phản ánh đầy đủ bối cảnh deployment |
| Exploit availability | Có mã khai thác hoặc bằng chứng khai thác thực tế không? | Làm tăng mức ưu tiên xử lý |
| Exploitation in the wild | Lỗ hổng có nằm trong danh sách hoặc nguồn cảnh báo khai thác đang diễn ra không? | Có thể cần phản ứng khẩn cấp |
| Reachability | Code hoặc package dễ bị ảnh hưởng có thể được gọi trong ứng dụng không? | Giúp đánh giá khả năng khai thác trong context cụ thể |
| Exposure | Thành phần nằm trên Internet-facing path, build system hay mạng nội bộ? | Xác định khả năng tiếp cận của attacker |
| Asset criticality | Service có ảnh hưởng tới dữ liệu hoặc chức năng quan trọng không? | Tăng tác động tiềm tàng |
| Fix availability | Có phiên bản đã vá hoặc biện pháp giảm thiểu được xác nhận không? | Xác định hành động khả thi |
| Dependency path | Thành phần trực tiếp hay bắc cầu, được đóng gói ở đâu? | Hỗ trợ tìm đúng nơi cần thay đổi |
| Compensating controls | Có sandbox, network restriction hoặc runtime mitigation không? | Có thể giảm rủi ro tạm thời, không thay thế bản vá khi cần |

CVSS là một đầu vào quan trọng nhưng không nên là tiêu chí duy nhất. Một lỗ hổng severity cao ở package không được nạp hoặc không nằm trên đường thực thi có thể có mức phơi nhiễm khác với lỗ hổng thấp hơn nhưng có thể bị khai thác từ endpoint công khai.

### 4.2. Reachability và VEX

Reachability analysis cố gắng xác định code bị ảnh hưởng có thể được ứng dụng gọi trong cấu hình hiện tại hay không. Kết quả này giúp ưu tiên, nhưng không phải bằng chứng tuyệt đối rằng component an toàn: reflection, plugin, dynamic loading hoặc đường gọi hiếm có thể khiến phân tích tĩnh bỏ sót.

Vulnerability Exploitability eXchange (VEX) có thể cung cấp tuyên bố về trạng thái ảnh hưởng của một sản phẩm đối với một vulnerability, ví dụ affected, not affected, fixed hoặc under investigation tùy định dạng và quy trình. VEX cần có nguồn, lý do, phiên bản sản phẩm và thời điểm đánh giá; không dùng nhãn `not affected` chung chung để đóng mọi cảnh báo.

### 4.3. Xác minh false positive và duplicate

Một package scanner báo lỗi có thể đã được vendor backport bản sửa mà vẫn giữ số phiên bản cũ, hoặc component bị nhầm do metadata không đầy đủ. Cần xác minh package source, build metadata, advisory và vendor statement trước khi loại bỏ finding.

Finding trùng từ nhiều scanner nên được hợp nhất theo vulnerability, component và artifact. Tuy nhiên, cần giữ lại nguồn và kết quả từng scanner để phục vụ audit và đánh giá độ tin cậy.

## 5. Ưu tiên cập nhật theo rủi ro và thời hạn

Một tổ chức thường có nhiều finding hơn khả năng xử lý ngay. Cần có chính sách ưu tiên và thời hạn phản hồi theo mức rủi ro.

Các mức có thể được định nghĩa như sau:

| Mức ưu tiên | Ví dụ điều kiện | Hướng xử lý |
|---|---|---|
| Khẩn cấp | Lỗ hổng đang bị khai thác, ảnh hưởng asset critical hoặc đường truy cập công khai; có biện pháp khả thi | Incident/security response, cô lập hoặc vá theo quy trình khẩn cấp |
| Cao | Severity cao, exploit đã công bố hoặc service có exposure đáng kể | Ưu tiên bản vá, kiểm thử tập trung và phát hành trong thời hạn chính sách |
| Trung bình | Có lỗ hổng nhưng exploitability/exposure thấp hơn hoặc cần điều kiện đặc biệt | Đưa vào sprint/update window và theo dõi deadline |
| Thấp | Rủi ro hạn chế, không có fix hoặc có kiểm soát giảm thiểu phù hợp | Theo dõi advisory, lên kế hoạch nâng cấp và review định kỳ |

Thời hạn cụ thể phải do tổ chức xác định theo threat model, quy định và năng lực vận hành. Ví dụ, tổ chức có thể đặt SLA theo ngày cho finding khẩn cấp và theo chu kỳ phát hành cho finding thấp; không nên sao chép một con số chung cho mọi loại tài sản.

### 5.1. Ưu tiên cả hệ thống build và runtime

Lỗ hổng trong CI runner, build plugin, package registry credential hoặc signing service có thể ảnh hưởng nhiều artifact downstream. Một lỗ hổng ở build infrastructure có thể có blast radius lớn hơn một package trong một ứng dụng riêng lẻ.

Do đó, triage cần xem xét cả:

- Component chạy trong production.
- Component có mặt trong artifact nhưng chỉ được dùng ở build/test.
- Build runner, action, plugin và dependency được thực thi với quyền truy cập source/secret.
- Công cụ ký artifact, registry, package proxy và deployment controller.
- Base image hoặc runtime dùng chung bởi nhiều service.

Không nên mặc định dependency chỉ dùng trong build là ít rủi ro. Một plugin build bị compromise có thể đánh cắp source hoặc credential và chèn mã độc vào artifact.

## 6. Thiết kế chính sách cập nhật và patch SLA

Patch policy cần xác định ai chịu trách nhiệm, finding nào được ưu tiên, thời hạn xử lý, bằng chứng hoàn tất và cách xin ngoại lệ.

Một policy nên quy định:

- Nguồn advisory và scanner được chấp nhận.
- Phạm vi component phải quét.
- Cách phân loại severity và exploitability.
- SLA theo criticality, exposure và tình trạng khai thác.
- Ai nhận finding và escalation khi quá hạn.
- Điều kiện block build/deploy.
- Bằng chứng cần lưu như SBOM mới, scan result và artifact digest.
- Cách xử lý khi chưa có bản vá.
- Exception owner, approver, expiry và mitigation.
- Quy trình cập nhật policy và thông báo thay đổi.

Ví dụ policy khái niệm:

```yaml
vulnerabilityPolicy:
  scope:
    - application-dependencies
    - container-images
    - build-tools
    - ci-runners
  findings:
    activelyExploited:
      action: incident-response
      blockNewRelease: true
    critical:
      action: prioritized-patch
      dueInDays: 3
    high:
      action: expedited-update
      dueInDays: 14
    medium:
      action: scheduled-update
      dueInDays: 60
  exception:
    requiresOwner: true
    requiresApprover: true
    requiresExpiry: true
```

Các thời hạn trong ví dụ chỉ để minh họa cấu trúc. Tổ chức phải hiệu chỉnh giá trị và hành động theo chính sách thực tế. Một finding đang bị khai thác có thể cần containment ngay cả khi chưa có fix; `dueInDays` không có nghĩa được phép chờ tới hạn mới phản ứng.

## 7. Tự động hóa cập nhật dependency

IDP có thể tích hợp bot hoặc workflow tạo pull request khi có phiên bản mới hoặc advisory ảnh hưởng dependency.

Một dependency update workflow thường gồm:

1. Theo dõi registry và advisory feed được tin cậy.
2. Resolve package/version bị ảnh hưởng trong lockfile và SBOM.
3. Tìm repository, artifact và service owner liên quan.
4. Xác định phiên bản đã vá hoặc đường nâng cấp được hỗ trợ.
5. Tạo branch/pull request với changelog, vulnerability reference và lý do cập nhật.
6. Chạy unit, integration, compatibility, security và license checks.
7. Yêu cầu review theo risk policy.
8. Merge, build artifact mới, tạo SBOM và provenance mới.
9. Triển khai theo rollout strategy và theo dõi telemetry.
10. Đóng finding sau khi xác minh artifact mới đã được triển khai tới đúng phạm vi.

Bot nên gom các update tương thích thành nhóm hợp lý để giảm số pull request, nhưng không gộp các thay đổi rủi ro cao khiến khó xác định nguyên nhân khi test thất bại. Không tự động merge mọi patch chỉ vì version number tăng; cần kiểm tra nguồn package, signature, changelog và test.

### 7.1. Pin phiên bản và lockfile

Pinning và lockfile giúp build tái tạo được, nhưng không nên biến thành cơ chế giữ dependency cũ vô thời hạn. Một lockfile phải được cập nhật có chủ đích và review. Bot có thể đề xuất update lockfile, còn pipeline xác minh dependency được resolve từ registry đã cấu hình.

Tránh dùng version range quá rộng cho dependency production nếu nó khiến build hôm nay và ngày mai resolve ra artifact khác nhau mà không có review. Ngược lại, pin cố định mà không có bot hoặc lịch cập nhật sẽ tạo ra backlog lỗ hổng.

### 7.2. Dependency bắc cầu

Lỗ hổng có thể nằm trong dependency bắc cầu mà service owner không khai báo trực tiếp. Workflow cần truy ngược dependency tree để xác định package cha cần nâng cấp, dependency override có an toàn không hoặc cần thay thư viện cha.

Không nên thêm override tùy tiện chỉ để scanner hết cảnh báo. Cần kiểm tra compatibility, API contract và liệu package mới có thực sự loại bỏ component dễ bị ảnh hưởng khỏi artifact.

## 8. Cập nhật base image và hệ điều hành

Container image thường chứa nhiều package hệ điều hành ngoài ứng dụng. Cập nhật dependency trong source không sửa được lỗ hổng nằm trong base image.

Một quy trình quản lý image nên:

- Duy trì danh sách base image được hỗ trợ và owner.
- Pin image theo digest trong build/release để tái tạo.
- Quét image khi build và định kỳ trong registry.
- Theo dõi advisory của distribution và nhà cung cấp image.
- Rebuild image từ base image đã vá thay vì sửa thủ công container đang chạy.
- Tạo artifact mới, SBOM và provenance mới sau khi rebuild.
- Kiểm thử startup, package compatibility, health và performance.
- Promotion image mới qua các môi trường theo policy.
- Loại bỏ image cũ theo retention và rollback window.

Container đang chạy thường được xem là immutable. Khi package hệ điều hành có lỗ hổng, cách xử lý bền vững là cập nhật Dockerfile/buildpack/base image rồi build lại và triển khai artifact mới. Vá trực tiếp trong container đang chạy không tạo ra trạng thái có thể tái tạo và sẽ mất khi container được thay thế.

### 8.1. Base image dùng chung

Đội nền tảng có thể duy trì base image chuẩn cho từng runtime, quét và ký image, rồi công bố qua catalog. Nhờ đó, service team chỉ cần chọn image đã được hỗ trợ và cập nhật theo thông báo. Nền tảng cần công bố version, digest, ngày phát hành, thời hạn hỗ trợ và lịch deprecation.

Nếu image dùng chung có vulnerability nghiêm trọng, IDP cần tìm toàn bộ consumer qua image digest/SBOM, thông báo owner và theo dõi rollout. Chỉ phát hành image mới mà không biết consumer nào còn chạy image cũ là chưa hoàn tất remediation.

## 9. Cập nhật runtime, compiler và build tool

Runtime như JDK, Node.js, Python hoặc .NET có vòng đời hỗ trợ và lịch phát hành riêng. Cập nhật runtime có thể sửa lỗ hổng, nhưng cũng ảnh hưởng behavior, memory, TLS, garbage collection hoặc API.

IDP nên công bố runtime catalog gồm:

- Phiên bản được khuyến nghị và phiên bản còn hỗ trợ.
- Phiên bản sắp hết hỗ trợ và ngày cần chuyển đổi.
- Base image hoặc toolchain tương ứng.
- Hướng dẫn migration và breaking changes.
- Compatibility matrix với framework, build tool và agent.
- Cách chọn phiên bản tạm thời nếu có exception được phê duyệt.

Compiler và build tool cũng là thành phần supply chain. Chúng có quyền đọc source, truy cập dependency và đôi khi nhận secret để publish artifact. Cần cập nhật runner, plugin và action; pin theo version/digest khi hỗ trợ; giới hạn quyền job và tránh chạy code không tin cậy trong runner có credential production.

## 10. Xác minh nguồn và tính toàn vẹn của bản cập nhật

Một bản cập nhật có thể chứa mã độc nếu package registry, maintainer account hoặc pipeline phát hành bị compromise. Vì vậy, cập nhật phiên bản mới không tự động đồng nghĩa với an toàn.

Trước khi chấp nhận update, cần xem xét:

- Package đến từ registry hoặc repository được phép.
- Tên package và namespace đúng, tránh dependency confusion/typosquatting.
- Checksum hoặc digest khớp với metadata tin cậy.
- Chữ ký artifact hoặc package được xác minh khi hệ sinh thái hỗ trợ.
- Release provenance cho biết source, builder và quy trình tạo artifact.
- Changelog/release note và advisory được xem xét.
- SBOM được tạo lại và liên kết với artifact mới.
- Build output không chứa component hoặc file không mong đợi.

Artifact signing giúp phát hiện thay đổi sau khi ký và xác định signer. Provenance cung cấp thông tin về nguồn và cách artifact được tạo. Hai cơ chế bổ sung nhau; chữ ký hợp lệ không chứng minh mã nguồn an toàn, và provenance hợp lệ không thay thế vulnerability scanning.

CI/CD nên xác minh chữ ký và provenance trước khi promotion, đồng thời chỉ tin builder identity và signing key được quản lý. Không dùng khóa ký chung được mount vào mọi build job.

## 11. Kiểm thử và rollout bản vá

Một bản vá cần được triển khai nhanh theo mức rủi ro nhưng vẫn phải xác minh rằng ứng dụng hoạt động đúng.

Các lớp kiểm thử có thể gồm:

- Dependency resolution và build reproducibility.
- Unit test cho logic bị ảnh hưởng.
- Integration test với database, broker hoặc API liên quan.
- Contract test cho provider/consumer.
- Security scan và policy check.
- Startup, health check và graceful shutdown.
- Performance/regression test nếu thay đổi runtime hoặc component quan trọng.
- Smoke test sau deployment.

Với bản vá khẩn cấp, có thể rút gọn một số bước theo quy trình incident đã phê duyệt, nhưng phải ghi lại kiểm tra đã bỏ qua, người chấp nhận rủi ro và kiểm thử bù sau triển khai. Không nên coi tình trạng khẩn cấp là lý do bỏ toàn bộ bằng chứng.

### 11.1. Update ring và rollout theo giai đoạn

Một mô hình update ring có thể gồm:

1. **Canary/internal:** triển khai lên môi trường nội bộ hoặc một nhóm service đại diện.
2. **Early adopters:** một số workload có owner sẵn sàng kiểm tra.
3. **Broad rollout:** triển khai cho phần lớn consumer sau khi tín hiệu ổn định.
4. **Enforced baseline:** chặn phiên bản cũ hoặc không còn hỗ trợ theo thời hạn policy.

Không phải mọi bản vá đều cần rollout chậm như nhau. Nếu lỗ hổng đang bị khai thác và service public, cần containment song song với rollout nhanh. Update ring phải đi kèm thời hạn tối đa để không biến canary thành nơi giữ phiên bản cũ vô thời hạn.

### 11.2. Theo dõi sau cập nhật

Theo dõi error rate, latency, restart, resource usage, queue lag, authentication failure và business KPI. Nếu bản vá gây regression, service owner cần quyết định rollback, roll forward hoặc áp dụng mitigation. Rollback cần xét tương thích dữ liệu và không tự động xóa các thay đổi đã ghi.

## 12. Cập nhật thành phần dùng chung trong IDP

Một số component có blast radius lớn vì nhiều nhóm phụ thuộc:

- Base image và runtime catalog.
- CI runner, build agent và shared action.
- Artifact registry và package proxy.
- Kubernetes add-on, ingress controller và service mesh.
- Secret manager integration, identity broker và certificate authority.
- Observability collector và security agent.
- IaC provider, module và deployment controller.

Đội nền tảng cần lập danh sách consumer, chọn thứ tự rollout và công bố thay đổi. Với component có API hoặc behavior thay đổi, cần compatibility window và migration guide. Nếu component bị compromise, cần có cách thu hồi trust hoặc cô lập ngay cả khi migration chưa hoàn tất.

Không nên cập nhật shared component trực tiếp cho tất cả tenant mà không có thử nghiệm tương thích. Đồng thời, không nên cho phép mỗi team tự duy trì một phiên bản cũ vô thời hạn; cần deprecation schedule và cơ chế exception có hạn.

## 13. Quản lý end-of-life và ngừng dùng thành phần

Thành phần hết hỗ trợ không còn nhận bản vá từ nhà cung cấp hoặc cộng đồng duy trì. Nó có thể chưa có CVE mới nhưng vẫn tạo rủi ro vì không còn nguồn sửa lỗi.

### 13.1. Phát hiện và thông báo EOL

Inventory cần theo dõi support status và ngày kết thúc hỗ trợ. Khi runtime, framework, image hoặc plugin sắp EOL, IDP nên:

- Xác định service/repository/artifact đang sử dụng.
- Xác định owner và criticality.
- Thông báo mốc EOL, rủi ro và phiên bản thay thế.
- Cung cấp migration guide, compatibility matrix và template mới.
- Tạo issue hoặc pull request theo dõi tiến độ.
- Đặt thời hạn chuyển đổi và escalation khi quá hạn.

Thông báo cần được gửi đủ sớm để nhóm có thể lên kế hoạch, đặc biệt với runtime major upgrade hoặc database driver thay đổi.

### 13.2. Quy trình retirement

1. **Inventory:** xác định toàn bộ consumer và phiên bản đang chạy.
2. **Deprecate:** đánh dấu thành phần không còn được khuyến nghị và chặn consumer mới nếu phù hợp.
3. **Migrate:** nâng cấp hoặc thay thế từng consumer; hỗ trợ kiểm thử tương thích.
4. **Verify:** kiểm tra artifact, runtime và production deployment không còn sử dụng thành phần cũ.
5. **Revoke:** thu hồi credential, registry permission, runner hoặc trust binding liên quan.
6. **Remove:** xóa template, image, plugin hoặc package khỏi catalog/registry theo retention.
7. **Record:** giữ audit, migration evidence và tombstone để truy vết.

Không nên xóa package hoặc image khỏi registry ngay khi thông báo EOL nếu consumer còn cần artifact để phục hồi hoặc điều tra. Retention cần phối hợp với security policy và rollback window.

### 13.3. Thay thế thành phần không còn được duy trì

Nếu không có phiên bản mới, cần đánh giá thay thế bằng thư viện khác, dịch vụ managed hoặc tự duy trì fork trong thời gian giới hạn. Fork tạo trách nhiệm mới: theo dõi upstream, backport patch, build/sign artifact, duy trì test và owner. Không nên xem fork là cách loại bỏ rủi ro mà không có năng lực duy trì.

## 14. Xử lý khi chưa có bản vá

Đôi khi vulnerability đã được công bố nhưng vendor chưa phát hành fix. Tổ chức cần quản lý rủi ro còn lại bằng biện pháp giảm thiểu có thể xác minh.

Các biện pháp tạm thời có thể gồm:

- Tắt chức năng hoặc code path dễ bị ảnh hưởng nếu an toàn.
- Giới hạn ingress/egress và chỉ cho phép nguồn tin cậy.
- Tăng xác thực, rate limit hoặc kiểm tra input tại boundary phù hợp.
- Cô lập workload hoặc chuyển sang segment ít phơi nhiễm hơn.
- Tắt plugin, endpoint hoặc dependency không cần thiết.
- Theo dõi indicator và tạo alert chuyên biệt.
- Chuẩn bị phương án thay thế hoặc rollback có đánh giá tương thích.

Mitigation phải gắn với vulnerability, component, service và thời hạn review. Cần ghi ai xác nhận biện pháp có hiệu quả và điều kiện nào khiến phải nâng mức phản ứng. Không được coi việc scanner tạm thời không phát hiện là bằng chứng lỗ hổng đã được khắc phục.

## 15. Exception và chấp nhận rủi ro có thời hạn

Một service có thể chưa thể cập nhật ngay vì không tương thích với runtime mới hoặc vendor chưa có bản vá. Exception giúp quản lý trường hợp này minh bạch thay vì để finding tồn tại không owner.

Exception record nên gồm:

- Finding ID, component, phiên bản và artifact/service bị ảnh hưởng.
- Lý do chưa thể patch hoặc retire.
- Exposure, exploitability và tác động đã đánh giá.
- Biện pháp giảm thiểu đang áp dụng.
- Owner chịu trách nhiệm và approver có thẩm quyền.
- Ngày hết hạn, mốc review và điều kiện thu hồi exception.
- Kế hoạch migration/patch và bằng chứng hoàn tất.

Exception không được dùng để loại bỏ finding khỏi inventory. Khi hết hạn, hệ thống cần cảnh báo và có thể chặn release mới theo policy. Gia hạn phải có đánh giá mới, không tự động kéo dài vô thời hạn.

## 16. Workflow quản lý vulnerability và update trong IDP

IDP có thể cung cấp workflow thống nhất để từ finding đi tới artifact đã vá và được triển khai.

```mermaid
flowchart TD
    A[SBOM, image and dependency scan] --> B[Normalize finding]
    B --> C[Resolve component consumers and owners]
    C --> D[Assess severity, exploitability and exposure]
    D --> E{Fix available?}
    E -->|No| F[Mitigate and create time-bound exception]
    F --> G[Monitor advisory and review]
    G --> E
    E -->|Yes| H[Create update PR or base image release]
    H --> I[Build, test and scan]
    I --> J{Policy passed?}
    J -->|No| K[Fix compatibility or request exception]
    K --> H
    J -->|Yes| L[Sign artifact and generate SBOM/provenance]
    L --> M[Canary and staged rollout]
    M --> N[Verify runtime inventory and telemetry]
    N --> O[Close finding with evidence]
```

Workflow nên có operation ID, trạng thái, owner và deadline. Finding chỉ nên được đóng khi có bằng chứng artifact đã được build và triển khai tới đúng environment hoặc thành phần đã được loại bỏ. Việc merge pull request không đồng nghĩa mọi production instance đã được cập nhật.

## 17. Ví dụ xuyên suốt: cập nhật thư viện trong dịch vụ API

`order-status-api` sử dụng thư viện `json-parser` trực tiếp và một package bắc cầu trong runtime image. Scanner phát hiện một advisory ảnh hưởng tới phiên bản đã đóng gói trong artifact production.

**Bước 1 — Tìm phạm vi:** IDP tra SBOM theo artifact digest, xác định repository, dependency cha, base image và các môi trường đang chạy. Service catalog cho biết owner là `team-commerce` và service có criticality cao.

**Bước 2 — Triage:** security feed cho thấy có exploit công khai. Team kiểm tra package source, phiên bản bị ảnh hưởng, reachability và exposure của API. Finding được ưu tiên cao; pipeline ngăn promotion artifact mới chứa phiên bản bị ảnh hưởng theo policy.

**Bước 3 — Chọn cách sửa:** bot tạo pull request nâng dependency cha lên phiên bản đã cập nhật transitive package. Đồng thời đội nền tảng rebuild base image để vá package hệ điều hành. Không sửa trực tiếp container production đang chạy.

**Bước 4 — Kiểm thử:** CI chạy unit/integration/contract test, scan lại dependency và image, xác minh SBOM không còn phiên bản dễ bị ảnh hưởng. Team review changelog và kiểm tra tương thích API.

**Bước 5 — Bằng chứng:** build tạo artifact digest mới, SBOM và provenance được liên kết; artifact được ký và lưu vào registry tin cậy.

**Bước 6 — Rollout:** triển khai canary, theo dõi error rate, latency, restart và business KPI. Khi ổn định, promotion tới các instance còn lại.

**Bước 7 — Xác minh:** runtime inventory xác nhận production không còn chạy artifact cũ. IDP đóng finding, lưu release, scan result và thời điểm hoàn tất. Artifact cũ được giữ theo retention/rollback policy rồi mới cleanup.

| Hạng mục | Trước cập nhật | Sau cập nhật |
|---|---|---|
| Dependency | Phiên bản bị advisory ảnh hưởng | Phiên bản đã vá được xác minh |
| Base image | Digest cũ có package OS dễ bị ảnh hưởng | Image mới đã rebuild và scan |
| Artifact | Digest production hiện tại | Digest mới, ký và có provenance |
| Kiểm thử | Finding đang mở | Unit, integration, contract và security scan đạt |
| Triển khai | Một số instance đang chạy bản cũ | Canary rồi rollout toàn bộ |
| Bằng chứng | SBOM cũ và finding | SBOM mới, scan result, runtime inventory và release record |

Ví dụ này cho thấy remediation cần cập nhật cả dependency ứng dụng và base image, rồi xác minh trạng thái runtime sau triển khai.

## 18. Trách nhiệm giữa đội nền tảng, service owner và security

Quản lý component cần owner rõ để finding không bị chuyển qua lại giữa các nhóm.

| Hoạt động | Platform team | Service owner | Security team |
|---|---|---|---|
| Component catalog và SBOM pipeline | Cung cấp công cụ, chuẩn và lưu trữ | Cung cấp metadata và build đúng pipeline | Xác định yêu cầu bằng chứng |
| Vulnerability detection | Vận hành scanner và nguồn dữ liệu | Bảo đảm artifact được scan | Theo dõi advisory, threat và triage guidance |
| Risk prioritization | Cung cấp asset metadata và policy workflow | Đánh giá impact và reachability trong service | Hướng dẫn mức rủi ro và exploit context |
| Dependency update | Cung cấp bot, registry và template | Review, sửa code và test compatibility | Tư vấn khi có rủi ro nghiêm trọng |
| Base image/runtime | Duy trì bản chuẩn và lịch deprecation | Chuyển workload sang bản được hỗ trợ | Định nghĩa security baseline |
| Exception | Cung cấp workflow và theo dõi expiry | Đề xuất mitigation và migration plan | Review/chấp nhận rủi ro theo thẩm quyền |
| Retirement | Gỡ template, image và platform integration | Xác nhận không còn consumer | Xác nhận điều kiện security và evidence |
| Verification | Cung cấp runtime inventory và rollout data | Xác nhận service healthy và phiên bản mới | Xác nhận finding được xử lý đúng tiêu chí |

Một tổ chức nhỏ có thể gộp vai trò, nhưng không nên để một finding không có owner hoặc người tự đề xuất cũng tự phê duyệt ngoại lệ rủi ro cao.

## 19. Đo lường hiệu quả cập nhật và retirement

Các chỉ số nên phản ánh mức độ giảm rủi ro và khả năng xử lý, không chỉ số lượng pull request được merge.

| Nhóm | Chỉ số gợi ý | Ý nghĩa |
|---|---|---|
| Inventory coverage | Tỷ lệ artifact có SBOM, tỷ lệ service có owner, tỷ lệ runtime được phát hiện | Có biết mình đang chạy gì không? |
| Remediation speed | Mean/median time to remediate theo mức rủi ro | Lỗ hổng tồn tại bao lâu trước khi được xử lý? |
| Exposure | Số finding đang bị khai thác, artifact production bị ảnh hưởng | Rủi ro thực tế còn lại ở mức nào? |
| Patch compliance | Tỷ lệ service đáp ứng patch SLA và finding quá hạn | Các nhóm có theo kịp policy không? |
| Update quality | Tỷ lệ update gây regression, rollback hoặc hotfix | Quy trình kiểm thử có đủ tốt không? |
| Base image adoption | Tỷ lệ workload dùng image được hỗ trợ, số image EOL còn chạy | Consumer có chuyển khỏi baseline cũ không? |
| Retirement | Thành phần EOL còn tồn tại, thời gian deprecation tới removal | Có loại bỏ được công nghệ không còn hỗ trợ không? |
| Exceptions | Số exception, tuổi exception, exception quá hạn | Rủi ro tạm thời có bị kéo dài không? |
| Supply-chain integrity | Tỷ lệ artifact có signature, provenance và SBOM hợp lệ | Có truy vết và xác minh nguồn artifact không? |

MTTR remediation nên được phân tích theo thời gian phát hiện, thời gian triage, thời gian chờ owner, thời gian sửa và thời gian rollout. Nếu pull request được merge nhanh nhưng rollout production chậm, chỉ số merge time sẽ che khuất thời gian phơi nhiễm thực tế.

## 20. Những sai lầm thường gặp

- **Chỉ quét source code:** bỏ sót OS package, base image, runtime, CI plugin và binary. Hãy inventory toàn bộ chuỗi build và runtime.
- **Không tạo SBOM gắn với artifact:** khó biết component nào nằm trong release đang chạy. Hãy lưu SBOM theo digest.
- **Dựa duy nhất vào CVSS:** không xét exploitability, reachability và exposure. Hãy triage theo bối cảnh tài sản.
- **Đóng finding khi merge PR:** artifact production có thể vẫn chạy phiên bản cũ. Hãy xác minh runtime inventory.
- **Sửa trực tiếp container đang chạy:** trạng thái không tái tạo và mất khi redeploy. Hãy rebuild image và triển khai artifact mới.
- **Pin dependency nhưng không cập nhật:** build ổn định nhưng tích lũy lỗ hổng. Hãy kết hợp lockfile với bot và deadline update.
- **Override transitive dependency thiếu kiểm thử:** có thể làm hỏng tương thích hoặc không loại bỏ component khỏi artifact. Hãy kiểm tra dependency tree và SBOM mới.
- **Tin mọi package version mới:** package registry hoặc maintainer có thể bị compromise. Hãy xác minh nguồn, signature và provenance.
- **Không quản lý runtime/CI tool:** build system cũng có quyền truy cập source và credential. Hãy quản lý như production asset.
- **Để exception vô thời hạn:** finding vẫn tồn tại mà không được xem lại. Hãy bắt buộc owner, approver và expiry.
- **Xóa artifact cũ quá sớm:** mất khả năng phục hồi và điều tra. Hãy phối hợp retention với security và rollback policy.
- **Không có retirement plan:** thành phần EOL tiếp tục được dùng dù đã có lựa chọn thay thế. Hãy theo dõi consumer và deadline chuyển đổi.

## 21. Kết luận

Quản lý cập nhật, bản vá và retirement cần bắt đầu từ inventory đáng tin cậy, SBOM gắn với artifact và ownership rõ ràng. Finding phải được ưu tiên theo severity, exploitability, reachability, exposure và criticality. Bản cập nhật cần đến từ nguồn được xác minh, được kiểm thử, ký và promotion theo giai đoạn; trạng thái remediation chỉ hoàn tất khi artifact mới thực sự chạy ở phạm vi cần thiết.

IDP có thể cung cấp component catalog, scanner, bot cập nhật, base image chuẩn, policy, workflow exception và runtime inventory để giảm công việc lặp lại. Với thành phần hết hỗ trợ hoặc không còn bản vá, cần deprecation, migration và retirement có kiểm soát. Khi mọi component có owner, thời hạn và bằng chứng vòng đời, tổ chức có thể giảm thời gian phơi nhiễm mà vẫn duy trì phần mềm có thể tái tạo và vận hành an toàn.
