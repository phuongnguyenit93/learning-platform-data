# Phân biệt nâng phiên bản template với nâng các dự án đã sinh trước đó

## 1. Hai hoạt động khác nhau trong vòng đời Internal Developer Platform

Trong **Internal Developer Platform (IDP)**, project template là một phần của lộ trình chuẩn giúp lập trình viên tự tạo repository, ứng dụng, pipeline, cấu hình triển khai, thông tin service catalog và khả năng quan sát. Khi đội nền tảng cải tiến template, một câu hỏi thường xuất hiện: **những dự án đã tạo trước đó có tự được nâng cấp hay không?**

Câu trả lời phụ thuộc vào cách thành phần được phân phối:

- **Nâng phiên bản template** là cập nhật bản thiết kế và công cụ khởi tạo để các lần tạo dự án tiếp theo nhận bộ khung, mặc định và hợp đồng mới.
- **Nâng dự án đã sinh** là thay đổi một repository hoặc workload cụ thể đã có chủ sở hữu, lịch sử commit, dữ liệu, dependency và trạng thái runtime riêng.
- **Nâng thành phần chung** là phát hành reusable workflow, SDK, Terraform module, Helm chart hoặc dịch vụ nền tảng được nhiều dự án tham chiếu. Tác động của nó phụ thuộc vào cách pin phiên bản hoặc cơ chế rollout.

Ba hoạt động này liên quan nhưng **không tự động xảy ra cùng nhau**. Đặc biệt, một template hoạt động giống “bản thiết kế tạo một lần” đối với các file được render thành mã nguồn; thay đổi bản thiết kế ngày mai không tự viết lại mã nguồn đã tạo hôm qua.

Ví dụ: ngày đầu, đội Checkout tạo `orders-api` bằng `node-http-service@2.1.0`. Sáu tháng sau, Platform Team phát hành `node-http-service@2.2.0` thêm kiểm tra dependency, cải thiện `Dockerfile` và đổi cấu hình telemetry. Dự án `orders-api` vẫn chứa các file, version dependency và workflow hiện có, trừ khi có một **quy trình cập nhật riêng** thay đổi repo hoặc thành phần runtime mà nó sử dụng.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt phiên bản template nguồn, snapshot được sinh, thành phần dùng chung và artifact đang triển khai.
2. Xác định thay đổi nào chỉ áp dụng cho dự án mới, thay đổi nào cần migration cho dự án cũ và thay đổi nào có thể ảnh hưởng trực tiếp tới runtime.
3. Thiết kế cách ghi nguồn gốc template và quản lý inventory các repository đang sử dụng golden path.
4. Chọn chiến lược nâng cấp phù hợp: PR, codemod, nâng dependency, thay module, thay policy hoặc rollout dịch vụ chung.
5. Thiết kế kiểm thử tương thích, canary, rollback, xử lý lỗi và phân chia trách nhiệm.
6. Đo mức cập nhật thực tế thay vì chỉ đếm số bản template đã phát hành.

## 2. Mô hình bốn lớp phiên bản cần phân biệt

Một dịch vụ trong IDP có thể mang nhiều phiên bản độc lập. Nếu chỉ lưu trường `templateVersion` rồi xem nó là “phiên bản của cả dịch vụ”, hệ thống sẽ đưa ra kết luận sai.

| Lớp | Ví dụ | Ai thay đổi? | Nó nói lên điều gì? |
| --- | --- | --- | --- |
| **Template nguồn** | `node-http-service@2.2.0` | Platform/template owner | Bộ khung và hợp đồng dành cho những lần tạo mới |
| **Repository đã sinh** | Repo `orders-api` tạo từ template `2.1.0` | Service owner | Lịch sử mã nguồn cụ thể, có thể đã tùy chỉnh |
| **Thành phần dùng chung được tham chiếu** | `node-ci@3.4.0`, SDK `1.5.0`, module IaC `4.2.0` | Component owner phát hành; repo owner nâng ref | Các dependency và quy trình đang được mã nguồn repo khai báo |
| **Artifact/runtime thực tế** | Container image digest, release revision, cluster resource | Deployment controller và người có quyền phát hành | Phiên bản thực sự đang chạy tại một môi trường |

Các thông tin trên có thể lệch nhau **một cách hợp lệ**. Một repo sinh từ template `2.1.0` có thể đang chạy SDK telemetry `1.7.0` dù phiên bản template hiện tại là `2.4.0`. Nó cũng có thể có commit thay đổi cấu trúc project vượt xa skeleton gốc.

Một hệ thống kiểm kê tốt không ép mọi phiên bản về cùng một số, mà ghi **mỗi phiên bản với nguồn chứng cứ và thời điểm quan sát**.

### Sơ đồ phụ thuộc phiên bản

~~~mermaid
flowchart LR
    T1[Template v2.1] -->|Scaffold lúc t0| R1[Repo orders-api]
    T2[Template v2.2] -->|Scaffold lúc t1| R2[Repo billing-api]
    T2 -.->|Chỉ tạo PR migration nếu cần| R1
    R1 -->|Tham chiếu revision đã pin| W1[Reusable CI v3.2]
    R2 -->|Tham chiếu revision đã pin| W2[Reusable CI v3.4]
    R1 -->|Build image digest D1| A1[Artifact D1]
    A1 -->|Deploy| P1[Production đang chạy D1]
    R1 -.->|Merge PR + build + deploy| A2[Artifact D2]
~~~

Mũi tên từ template mới đến repo cũ là **hành động migration có điều kiện**. Không có cơ chế đồng bộ mặc định giữa hai bản nếu dữ liệu đã được sinh thành các file riêng.

## 3. Dòng thời gian minh họa: trước và sau khi template thay đổi

Giả sử template ban đầu tạo ứng dụng Node.js:

| Thời điểm | Template Registry | Repo `orders-api` | Repo mới `billing-api` |
| --- | --- | --- | --- |
| **t0** | `node-http-service@2.1.0` đang dùng | Được tạo với CI v3.2, SDK v1.4, Dockerfile A | Chưa tồn tại |
| **t1** | Phát hành `2.2.0` với CI v3.4, SDK v1.5, Dockerfile B | Vẫn có CI v3.2, SDK v1.4, Dockerfile A | Nếu tạo lúc này, nhận mặc định mới |
| **t2** | `2.2.0` tiếp tục được hỗ trợ | Bot mở PR nâng CI/SDK, owner đang review | Đã có CI v3.4 và SDK v1.5 |
| **t3** | Không bắt buộc phát hành template thêm | PR được merge, CI xanh, build artifact mới | Không thay đổi |
| **t4** | Không thay đổi | Production được deploy artifact mới và xác minh | Không thay đổi |

Ở `t1`, **nâng template thành công nhưng chưa có dự án cũ nào được nâng**. Ở `t3`, repo `orders-api` đã cập nhật code; nếu production vẫn chạy image cũ thì bản nâng cấp **chưa có hiệu lực ở môi trường production**. Chỉ sau `t4` mới có bằng chứng runtime dùng artifact đã sửa.

### Một ma trận tác động khi template đổi

| Thay đổi trong template mới | Dự án mới | Dự án cũ đã sinh | Cần làm gì nếu muốn áp dụng cho dự án cũ? |
| --- | --- | --- | --- |
| Thêm file `.editorconfig` | Có mặc định mới | Không tự xuất hiện | PR thêm file nếu có giá trị |
| Sửa `Dockerfile` lỗi thời | Nhận bản sửa | Vẫn dùng file riêng | PR/codemod và build lại image |
| Đổi `README.md` mẫu | Nhận hướng dẫn mới | Không đổi runbook | PR chỉnh hướng dẫn, giữ phần viết riêng |
| Nâng package SDK | Nhận version mặc định mới | Lockfile và image cũ | PR dependency, test, build, deploy |
| Nâng reusable CI workflow | Nhận ref mới | Ref pin cũ vẫn tồn tại | PR nâng ref; CI chạy lại |
| Đổi policy trên self-service API | Yêu cầu tạo mới chịu policy mới | Repo cũ không đổi trực tiếp | Xác định phạm vi enforcement, xử lý ngoại lệ nếu policy áp cho resource cũ |
| Rollout backend secret manager | Sử dụng backend mới | Có thể ảnh hưởng client đang chạy | Kiểm thử tương thích, canary, SLO và rollback phía platform |

Bảng này giúp tránh phát biểu mơ hồ như “đã fix trong template nên toàn bộ dịch vụ đã an toàn”. Chỉ khi biết nơi lưu và cách thực thi của thay đổi mới kết luận được phạm vi hiệu lực.

## 4. Template là sản phẩm có phiên bản, nhưng repository có vòng đời riêng

Template nên có **owner, hợp đồng input/output, phiên bản phát hành, changelog, trạng thái hỗ trợ và bộ kiểm thử**. Repository đã được sinh cũng có owner, lịch sử Git, pull request, dependency, môi trường triển khai và lịch phát hành độc lập.

### Ba nhóm nội dung trong repo

1. **Nội dung khởi tạo một lần:** `src/`, `test/`, `README.md`, `catalog-info.yaml` hoặc file cấu hình được render. Khi tạo xong, đây là mã của dịch vụ và có thể đã được chỉnh theo nhu cầu nghiệp vụ.
2. **Tham chiếu có version:** reusable workflow, module Terraform/Helm, package SDK, container base image. Repo giữ khai báo phiên bản; thành phần thực được lấy từ nguồn khác.
3. **Tích hợp được quản lý tập trung:** quyền truy cập, chính sách admission, secret manager, service catalog backend, registry hoặc self-service API. Một số thay đổi có thể được thực thi trực tiếp từ hệ thống trung tâm mà không sửa repo.

**Quyền sở hữu không chuyển toàn bộ theo template.** Platform Team nên chịu trách nhiệm chất lượng bộ khung và shared components; Service Owner chịu trách nhiệm tính đúng đắn, việc áp dụng cập nhật vào repo, phát hành và vận hành ứng dụng; Security/Policy Owner chịu trách nhiệm đối với các quy định bắt buộc.

### Vì sao không nên “scaffold lại” trực tiếp lên repo cũ?

Giả sử `orders-api` đã thêm hàng chục module nghiệp vụ và chỉnh `Dockerfile` cho nhu cầu riêng. Nếu chạy template `2.2.0` rồi chép đè toàn bộ file, hệ thống có thể xóa business logic, thay script, phá đường dẫn, thay owner catalog và gây mất cấu hình bí mật. Ngay cả khi Git cho phép revert, thao tác đó có thể tạo các thay đổi ngoài ý muốn đã triển khai.

Muốn nâng repo cũ cần **phân tích thay đổi và migration theo hợp đồng**, có diff và kiểm thử, không coi repository như một thư mục rỗng.

## 5. Đặt chính sách phiên bản cho template

Không có một quy ước versioning duy nhất phù hợp mọi tổ chức. **Semantic Versioning** có thể hữu ích nếu đội nền tảng định nghĩa rõ điều gì được xem là phá vỡ tương thích.

| Loại thay đổi | Ví dụ | Cách đối xử trong hợp đồng version |
| --- | --- | --- |
| Sửa lỗi nhỏ, không đổi input/output | Sửa lỗi escape trong README | Có thể là patch, vẫn cần test render |
| Thêm chức năng tùy chọn tương thích | Thêm tùy chọn telemetry được hỗ trợ | Có thể là minor nếu không phá điều kiện cũ |
| Đổi tham số bắt buộc | Thêm `ownerCostCenter` bắt buộc | Cần xét breaking change, migration hoặc API version mới |
| Đổi layout quan trọng | Đổi `src/`, scripts CI và đường dẫn build | Có thể là major, cần release note |
| Bỏ runtime cũ | Ngừng hỗ trợ Node version cũ | Breaking đối với consumers đang phụ thuộc |
| Tăng chuẩn bảo mật bắt buộc | Không cho repo công khai chứa dữ liệu nội bộ | Quyết định policy có vòng đời và ngày hiệu lực riêng |

**SemVer không thay thế hợp đồng hỗ trợ.** Một patch có thể thay hành vi logging hoặc hiệu năng; một minor của Terraform module có thể tạo resource diff đáng kể. Phải nêu rõ version nào được test, version nào hết hỗ trợ và quy trình xử lý các trường hợp không tương thích.

### Một bộ metadata template minh họa

~~~yaml
# template-release.yaml - schema nội bộ minh họa
id: node-http-service
version: 2.2.0
owner: group:default/platform-team
lifecycle: active
contract:
  apiVersion: v2
  supportedWorkloads: [http-service]
  supportedRuntimeMajors: [22, 24]
migration:
  from:
    - "2.1.x"
  guide: "catalog://templates/node-http-service/migration-2.2"
~~~

Đây là **đặc tả minh họa do tổ chức tự định nghĩa**, không phải schema chuẩn của một Scaffolder, Git provider hoặc service catalog cụ thể. Trước khi triển khai, phải chọn format thật, nguồn registry và cách kiểm tra metadata.

### Không coi số version là khả năng tự động di chuyển

Một tag `v2.2.0` chỉ mô tả **một bản được phát hành**. Nó không chứa sẵn phép biến đổi mã của mọi repository đã từng sinh ra. Nếu muốn hỗ trợ nâng từ `2.1.x` sang `2.2.0`, cần một kế hoạch migration hoặc bộ công cụ có khả năng xét từng cấu trúc, version dependency và customization của consumer.

## 6. Lưu dấu vết nguồn khởi tạo và trạng thái hiện hành

Để biết dự án cũ nào cần hành động, IDP phải kết nối **template lineage** với inventory các repo và tài nguyên đang chạy.

### Dấu vết nguồn của repo

Sau khi tạo dự án, có thể sinh file:

~~~yaml
# template.lock.yaml - dữ liệu không nhạy cảm
template:
  id: node-http-service
  version: 2.1.0
  source: internal-developer-platform
service:
  name: orders-api
  ownerRef: group:default/team-checkout
~~~

File chỉ ghi **nguồn gốc tại thời điểm scaffold**. Không nên sửa `template.version` thành `2.2.0` sau khi chỉ nâng một package: repo vẫn được tạo từ `2.1.0`. Nếu cần ghi trạng thái migration, có thể có trường **migration history** riêng và nguồn chứng cứ cho từng bước, không thay lịch sử khởi tạo.

### Dữ liệu inventory cần theo dõi

| Trường | Nguồn đáng tin cậy | Mục đích |
| --- | --- | --- |
| `catalogRef`, owner, lifecycle | Catalog/identity | Tìm đội chịu trách nhiệm |
| Repo URL, branch/revision | Git host thực tế | Xác định kho và commit hiện hành |
| Template gốc/version | Audit scaffolder + metadata | Xác định nhóm repo có thể cần migration |
| CI workflow ref | File workflow trong repo | Biết version thực đang gọi |
| Package dependency | Manifest + lockfile | Biết cây phụ thuộc được resolve |
| IaC module/chart ref | File IaC/lock được duyệt | Biết version mong muốn của hạ tầng |
| Image digest/release revision | Registry + deployment controller | Biết artifact thực đang chạy |
| `observedAt`, source | Collector/inventory | Đánh giá tính mới của dữ liệu |

Inventory cần phân biệt **desired state** trong Git và **observed state** trong runtime. Nếu `main` đã nâng dependency nhưng production chưa rollout, báo cáo “đã vá toàn bộ” sẽ sai.

### Mẫu bản ghi inventory

~~~json
{
  "catalogRef": "component:default/orders-api",
  "owner": "group:default/team-checkout",
  "repository": "example-org/orders-api",
  "createdFromTemplate": {
    "id": "node-http-service",
    "version": "2.1.0"
  },
  "currentReferences": {
    "ciWorkflow": "node-ci@3.2.0",
    "telemetrySdk": "1.4.2",
    "infrastructureModule": "4.1.0"
  },
  "deployment": {
    "environment": "production",
    "artifactDigest": "sha256:<digest-from-provider>"
  },
  "observedAt": "2026-12-01T09:00:00Z"
}
~~~

Đây là JSON **minh họa**, trong đó chuỗi digest chỉ là placeholder giải thích định dạng. Khi triển khai thật, lấy digest/URL từ provider và không tuyên bố đó là bản thực khi chưa được đọc lại. Nếu nguồn inventory đã cũ hoặc component chưa định danh được, hiển thị `UNKNOWN` hoặc “chưa xác minh”, không đoán phiên bản dựa trên tên folder.

## 7. Quy trình phát hành phiên bản template mới

Nâng template chính là **phát hành một sản phẩm platform**. Đội nền tảng phải chứng minh bản phát hành mới tạo ra dự án dùng được, không phá contract và tuân thủ tiêu chuẩn tổ chức.

### Quy trình đề xuất

1. **Định nghĩa thay đổi:** ghi rõ bug/feature/policy cần giải quyết, nhóm người dùng, affected files và thay đổi hợp đồng.
2. **Chọn version và compatibility:** xác định patch/minor/major theo tiêu chí nội bộ, runtime/stack còn hỗ trợ và kế hoạch deprecation.
3. **Render fixture:** sinh dự án với input chuẩn, input biên, loại workload và điều kiện có/không có deployment được hỗ trợ.
4. **Kiểm tra artifact:** parse YAML/JSON, xác nhận placeholder, catalog owner, CI workflow, quyền và cấu hình hạ tầng.
5. **Build/test dự án được sinh:** install qua lockfile, lint, unit/integration test, build và runtime smoke trong sandbox khi phù hợp.
6. **Chạy security/policy gate:** secret scan, dependency, CI permission, IaC/admission policy và supply-chain checks.
7. **Canary tạo dự án mới:** thử trong sandbox Git/catalog/provisioning; xác minh repository, pipeline, catalog và các đường dẫn thực.
8. **Review và publish:** phát hành vào template registry, ghi changelog, owner, hỗ trợ và cách nâng.
9. **Theo dõi:** tỷ lệ tạo thành công, first green build, ticket phát sinh và lỗi theo template version.

~~~mermaid
flowchart LR
    A[PR sửa template] --> B[Render matrix]
    B --> C[Build, test, policy]
    C --> D[Sandbox creation]
    D --> E{Đạt output contract?}
    E -->|Không| F[Sửa và kiểm tra lại]
    F --> B
    E -->|Có| G[Publish template version]
    G --> H[Nhóm tạo dự án mới dùng version mới]
    G --> I[Đánh giá cần migration các repo cũ]
~~~

Bước cuối cùng **đánh giá** tác động đối với repo cũ, không đồng nghĩa tự động nâng cấp chúng. Nếu bản phát hành sửa một lỗ hổng trong file mà 200 repo cũ đã copy, công việc của nền tảng chưa xong chỉ vì template release xanh.

### Release note cần trả lời

Release note tốt cho `node-http-service@2.2.0` nên nêu: tập thay đổi, mức tương thích, runtime/toolchain, các lỗi đã sửa, policy mới, khác biệt trong repo sinh ra, repo cũ có bị ảnh hưởng không, thành phần nào nên nâng, test/rollback và nơi hỗ trợ. Nhờ đó service owners có thể đánh giá việc migration dựa trên tác động thay vì chỉ nhìn số version.

## 8. Khi nào cần nâng các dự án cũ?

Không phải mọi chỉnh sửa template đều đáng để backport sang repo cũ. Ưu tiên dựa trên **rủi ro và lợi ích của thay đổi**, không dựa vào chênh lệch số version.

| Thay đổi | Có nên áp dụng cho repo cũ? | Tiêu chí quyết định |
| --- | --- | --- |
| Sửa lỗi security trong Dockerfile hoặc dependency | Thường có, theo mức độ ảnh hưởng | CVE, runtime exposure, bản vá khả dụng |
| Đổi quyền CI từ rộng sang tối thiểu | Thường nên | Kiểm tra job có thực sự cần quyền cũ không |
| Sửa quy trình rollback hoặc cảnh báo quan trọng | Nên đánh giá | Yêu cầu độ tin cậy và môi trường sử dụng |
| Cập nhật mẫu README giới thiệu | Tùy nhu cầu | Repo cũ đã có tài liệu tốt chưa? |
| Thêm template mới cho ngôn ngữ khác | Không liên quan | Không thay đổi nhu cầu repo hiện tại |
| Thay bộ khung thư mục vì sở thích | Thường không bắt buộc | Chi phí migration, tác động developer |
| Nâng runtime đã hết hỗ trợ | Cần kế hoạch | Support window, dependency compatibility, security |
| Đổi schema catalog bắt buộc | Có, theo thời hạn chuyển đổi | Hiệu lực schema, backward compatibility, owner |
| Thêm module telemetry chung | Tùy hợp đồng observability | Giá trị vận hành, overhead, thời hạn hỗ trợ |

Một cách ưu tiên thực tế là dùng ba mức: **bắt buộc theo policy/security**, **khuyến nghị theo reliability/support**, và **tùy chọn để cải thiện DX**. Mỗi mức có deadline/luồng hỗ trợ khác nhau; không đánh đồng mọi cập nhật minor thành việc production phải làm ngay.

### Một phép kiểm tra khi ra quyết định

Hãy trả lời bốn câu:

- **Lỗ hổng hoặc vấn đề có hiện diện trong repo/runtime cũ không?** Không có thì không cần PR chỉ vì template mới hơn.
- **Phần thay đổi là snapshot hay dependency được tham chiếu?** Snapshot cần diff/migration; dependency có thể nâng ref/lockfile.
- **Nó có phá contract hoặc dữ liệu hiện có không?** Nếu có, cần migration theo bước và kiểm thử tích hợp sâu.
- **Ai có quyền merge/deploy và chấp nhận rủi ro?** Bản vá bắt buộc vẫn phải qua cơ chế được phê duyệt, có audit.

## 9. Những cách nâng dự án đã sinh

Nên chọn **cơ chế phân phối nâng cấp nhỏ nhất phù hợp**, thay vì luôn tạo lại repository.

### 9.1. Nâng dependency bằng pull request

Dùng cho SDK logging, client library, base image hoặc reusable workflow được pin. Bot hoặc đội nền tảng sửa version/ref và lockfile, tạo PR, gắn reviewer thuộc service owner. CI kiểm tra unit/integration, compatibility và policy trước khi merge.

~~~diff
- "@example/telemetry-node": "1.4.2"
+ "@example/telemetry-node": "1.5.0"
~~~

Đây chỉ là diff minh họa trong `package.json`. Khi nâng package thật phải cập nhật lockfile, kiểm tra dependency tree và xây image/release mới; thay manifest không tự thay production.

### 9.2. Nâng reusable workflow

Repo gọi workflow nền tảng bằng ref bất biến. Một PR thay SHA/tag được kiểm soát; những bước khác và quyền token vẫn được test ở repo consumer. Có thể rollout theo cohort để giảm tác động đồng thời.

~~~yaml
# .github/workflows/ci.yml - ví dụ gọi reusable workflow
name: Service CI
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

jobs:
  verify:
    uses: example-org/platform-workflows/.github/workflows/node-ci.yml@0123456789abcdef0123456789abcdef01234567
    permissions:
      contents: read
~~~

SHA trên là **giá trị giả minh họa cú pháp**; version thực phải tham chiếu commit đã phê duyệt, với quyền chia sẻ workflow/registry chính xác. Đội nền tảng phát hành workflow mới **không tự đổi** commit trong file này.

### 9.3. Migration bằng codemod

Dùng khi đổi API, cấu trúc source hoặc tên cấu hình. Codemod nên xác định phạm vi bằng AST/parser khi có thể, không thay chuỗi toàn repo. Nó phải idempotent, không phá mã đã tùy chỉnh, cung cấp diff xem trước và báo trường hợp chưa xử lý.

Ví dụ migration từ cấu hình cũ `telemetry.init()` sang factory mới có thể phải chỉnh import và cách khởi tạo; đây là thay đổi hành vi cần unit/integration test. Không được gọi một regex replace đơn giản là migration “an toàn cho mọi repo”.

### 9.4. Nâng module hạ tầng

Terraform module hoặc Helm chart có version. PR đổi ref/chart version và chạy validate, plan/diff, policy-as-code; owner được ủy quyền duyệt các thay đổi resource. Nếu module có thể xóa hoặc thay thế database, plan phải được xem kỹ và có kế hoạch bảo vệ dữ liệu.

### 9.5. Enforce chính sách tập trung

Một số rule bắt buộc như quyền tạo resource, registry allowlist, quota hay admission cần được thực thi ở control plane/provider. Thay policy có thể ảnh hưởng các dịch vụ cũ **mà không cần sửa template**, nhưng rollout cần phân loại đối tượng, gửi thông báo, đo vi phạm và cho phép ngoại lệ có thời hạn theo quyền.

### 9.6. Nâng runtime platform service

Nếu các ứng dụng gọi API secret manager hoặc service discovery chung, đội platform có thể triển khai backend mới trực tiếp. Khi đó trách nhiệm là duy trì backward compatibility, contract test với consumers, canary và rollback, vì từng repo không thể pin commit backend như pin workflow.

## 10. Migration có kiểm soát thay vì “ép repo cũ giống template mới”

Một migration nên diễn đạt rõ **từ trạng thái nào sang trạng thái nào**, và điều kiện an toàn. Không nhất thiết repo cũ phải có cây thư mục y hệt template mới.

### Phân loại khác biệt

| Trường hợp | Ví dụ | Cách ứng xử |
| --- | --- | --- |
| **Outdated dependency** | SDK đang ở bản có lỗ hổng | PR nâng package + lockfile, kiểm tra runtime |
| **Missing policy** | CI thiếu bước scan bắt buộc | Sửa workflow và kiểm tra enforcement thực tế |
| **Intentional customization** | Ứng dụng có Dockerfile riêng hợp lệ | Giữ tùy chỉnh, chỉ thay phần bắt buộc |
| **Unsupported template generation** | Repo cũ dùng runtime hết hỗ trợ | Đề xuất migration theo support window |
| **Runtime drift** | Git có chart mới nhưng cluster chạy chart cũ | Xử lý rollout/GitOps reconciliation |
| **Legacy metadata** | Catalog owner ref dùng schema cũ | Migration catalog có đối chiếu quyền |
| **Unmanaged repo** | Repo không còn owner hoặc thiếu audit | Xác minh ownership trước khi tự sửa |

### Phương pháp ba chiều để tránh ghi đè

Khi có thể, so sánh:

1. **Base:** file trong template version đã dùng ở lần tạo ban đầu.
2. **Current:** file hiện tại trong repo sau các tùy chỉnh hợp lệ.
3. **Target:** nội dung mong muốn từ migration hoặc thành phần mới.

Một công cụ migration có thể tạo **three-way diff**, giữ phần sửa của developer và đánh dấu conflict. Nhưng với YAML, code hoặc IaC, so text thuần không luôn giữ được ngữ nghĩa; khi cần hãy dùng parser/AST, schema và test thực.

~~~mermaid
flowchart TB
    A[Inventory xác định repo cũ] --> B[Đọc base, current, target]
    B --> C{Thay đổi tự động an toàn?}
    C -->|Có| D[Tạo PR có diff + changelog]
    C -->|Không| E[Flag conflict, hướng dẫn thủ công]
    D --> F[Build, test, policy, migration checks]
    E --> F
    F --> G{Owner phê duyệt?}
    G -->|Có| H[Merge và release theo môi trường]
    G -->|Không| I[Điều chỉnh, ngoại lệ hoặc hoãn]
    H --> J[Readback runtime + đóng inventory]
~~~

Nếu phát hiện các file nghiệp vụ bị đổi trái phạm vi, automation nên **dừng và yêu cầu review**. Mục tiêu không phải làm mọi repo trông giống snapshot mới mà là nâng những năng lực cần thiết, giữ trách nhiệm của service owner.

## 11. Một công việc migration nên có hợp đồng riêng

Tương tự project creation, **upgrade operation** phải có hợp đồng đầu vào/đầu ra, trạng thái và bằng chứng. Một API minh họa:

~~~json
{
  "operationId": "upgrade-2048",
  "target": {
    "catalogRef": "component:default/orders-api",
    "repository": "example-org/orders-api"
  },
  "change": {
    "kind": "workflow-update",
    "componentId": "node-ci",
    "from": "3.2.0",
    "to": "3.4.0"
  },
  "strategy": "pull-request",
  "status": "PR_OPEN",
  "pullRequestUrl": "https://github.com/example-org/orders-api/pull/123"
}
~~~

Tất cả giá trị là **ví dụ**, không phải operation thực. Các trạng thái có thể là `DISCOVERED`, `PR_PREPARED`, `PR_OPEN`, `VALIDATING`, `MERGED`, `DEPLOYED`, `VERIFIED`, `BLOCKED` hoặc `FAILED`. Không trả `VERIFIED` khi chỉ mới mở PR.

### Idempotency và trạng thái thay đổi theo thời gian

Nếu bot nhận thông báo cùng một advisory hai lần, nó không nên tạo hai PR trùng. Khóa idempotency có thể gắn với **repo + component + targetVersion + campaignId**, đồng thời kiểm tra PR còn tồn tại và source revision trước khi cập nhật. Nếu source repo đã thay đổi, bot nên rebase/recompute diff an toàn, không âm thầm áp patch cũ.

Nếu bước tạo PR thất bại sau khi commit trên nhánh tạm, phải lưu lại branch/commit và có đường retry hoặc dọn theo phạm vi kiểm soát. Nếu PR đã merge nhưng deploy lỗi, không được đánh dấu nâng cấp “thất bại hoàn toàn” và quên những thay đổi đã tồn tại; cần tách **source updated** và **runtime pending/failed**.

## 12. Quản lý tương thích và thay đổi phá vỡ hợp đồng

Một template release có thể thay schema input, output, runtime hoặc cách tổ chức mã. **Breaking change** cần kế hoạch rõ, nhất là khi nâng repo cũ.

| Loại thay đổi | Trước | Sau | Rủi ro khi migration |
| --- | --- | --- | --- |
| Input template | `deploymentTarget` tùy chọn | Bắt buộc chọn target | Automation tạo project cũ có thể fail |
| CI scripts | `npm run verify` | `npm run lint` + `npm test` | Repo cũ thiếu script |
| Node/runtime | Node major cũ | Node major mới | Phụ thuộc native, build và production runtime |
| Package telemetry | API `init()` | API `createTelemetry()` | Code ứng dụng phải đổi |
| Catalog schema | Owner string cũ | Entity reference có namespace | Metadata và quyền có thể mất liên kết |
| IaC module | Resource layout A | Resource layout B | Plan có thể thay resource đang giữ dữ liệu |
| API platform | `/v1` | `/v2` | Consumer cần migration trước khi v1 ngừng |
| Naming convention | Slug cho phép dấu gạch dưới | Slug mới chỉ có dấu gạch nối | Không thể đổi tên repo/catalog/DNS ngầm |

Với các thay đổi này, đội nền tảng cần cung cấp compatibility matrix, hướng dẫn migration, công cụ chuyển đổi khi khả thi, bài test đại diện và lịch deprecation. Đội sở hữu ứng dụng phải xác nhận behavior và rollout theo môi trường.

### Không nhất thiết rename dự án cũ vì naming policy mới

Một IDP có thể siết quy tắc tên để các dự án **mới** không dùng dấu gạch dưới. Nhưng rename `legacy_orders_api` đã chạy có thể ảnh hưởng URL repository, catalog ref, Docker image, DNS, dashboards, scripts và consumers. Nên cho phép identity cũ tồn tại trong một giai đoạn có kiểm soát, rồi thực hiện migration tường minh khi có nhu cầu và đánh giá đầy đủ tác động.

### Database và dữ liệu có trạng thái

Nếu template mới thay ORM hoặc cơ chế migration database, không thể áp vào dự án cũ bằng cách chép file. Cần kế hoạch schema evolution tương thích, backup, môi trường thử nghiệm, thứ tự thay đổi và rollback/roll-forward theo khả năng thực tế. **Rollback application không đảm bảo tự rollback dữ liệu**.

## 13. Kiểm thử migration khác kiểm thử template mới

Hai hoạt động phải có pipeline kiểm thử riêng.

| Loại kiểm thử | Template release | Nâng repo đã có |
| --- | --- | --- |
| Fixture đầu vào hợp lệ | Render dự án mới từ đầu | Xác định version/shape repo hiện tại |
| Generated structure | Kiểm tra file từ skeleton | Đảm bảo patch giữ tùy chỉnh hợp lệ |
| Build/test | Repository mới được sinh chạy xanh | Repository **đang có** sau migration chạy xanh |
| Policy/security | Artifact mẫu tuân thủ chuẩn | Repo sau nâng và target resource tuân thủ chuẩn |
| Contract | Hợp đồng input/output template | Hợp đồng cũ/mới, API consumers, CI và runtime |
| Data/IaC state | Sandbox mới, tài nguyên sạch | Plan trên state hiện tại, bảo vệ dữ liệu |
| Rollout | Canary tạo project mới | Canary repo/môi trường đã chạy |
| Rollback | Trở về bản template được hỗ trợ | Revert PR/deploy/roll-forward dữ liệu tùy loại |
| Ownership | Template owner review release | Service owner phê duyệt ảnh hưởng đến app |

Một bộ template test xanh **không chứng minh** migration lên mọi repository cũ an toàn, vì những repo đó đã có lịch sử và customization khác nhau.

### Kiểm thử migration theo trạng thái đầu vào

Nên có fixture của repo theo các nhóm:

- Repo mới sinh chưa có custom code.
- Repo có thay đổi README và CI riêng hợp lệ.
- Repo dùng phiên bản dependency quá cũ.
- Repo có ref được nâng thủ công từ trước.
- Repo không có file dự kiến vì đã migrate theo cách khác.
- Repo có manifest bị sửa lớn, đòi hướng dẫn thủ công.
- Repo có nguồn dữ liệu/infra state cần bảo vệ.

Đối với codemod, kiểm thử **idempotency**: chạy lần hai không tạo thêm thay đổi. Kiểm tra migration có xử lý thiếu file, nguồn version không hỗ trợ và conflict an toàn. Với infra, kiểm tra plan/diff và approval; không lấy test trên sandbox sạch làm bằng chứng rằng state production sẽ giữ nguyên.

### Ví dụ BDD

~~~text
Given: orders-api sinh từ node-http-service@2.1.0
And:   repo đã thêm script test:integration riêng của team-checkout
And:   CI dùng node-ci@3.2.0
When:  chạy migration nâng node-ci lên 3.4.0
Then:  chỉ ref và cấu hình liên quan được đề xuất thay đổi
And:   script test:integration của ứng dụng được giữ nguyên
And:   pull request có diff và migration notes
And:   CI của repository vượt qua checks bắt buộc
And:   không có auto-deploy nếu chính sách yêu cầu phê duyệt
~~~

## 14. Rollout, rollback và nâng cấp trong điều kiện có rủi ro

Phạm vi lỗi của **template release** thường ảnh hưởng những dự án tạo mới trong khoảng version đó. Phạm vi lỗi của **shared workflow trôi theo branch**, **policy trung tâm**, hoặc **runtime service** có thể lớn hơn nhiều.

### Một chiến lược rollout theo nhóm

1. **Đánh giá phạm vi:** inventory xác định chính xác repo và runtime liên quan.
2. **Canary:** chọn vài ứng dụng đại diện có owner hợp tác, môi trường và dependency khác nhau.
3. **Theo dõi:** CI success, runtime error, latency, tài nguyên, telemetry và yêu cầu hỗ trợ.
4. **Mở rộng:** nâng theo cohort với giới hạn số lượng, cảnh báo và tiêu chí dừng.
5. **Hoàn tất:** xác minh trạng thái source và runtime theo phạm vi đã cam kết.
6. **Phản hồi:** cập nhật migration tooling và template release nếu phát hiện lỗi hệ thống.

### Rollback phụ thuộc loại cập nhật

| Đối tượng | Cách phục hồi thường gặp | Giới hạn cần lưu ý |
| --- | --- | --- |
| Template registry | Ngừng chọn version mới, quay về version được hỗ trợ | Không sửa những repo đã tạo bằng version lỗi |
| CI workflow ref | Revert PR/pin ref trước | Nếu policy security yêu cầu ref mới, cần biện pháp thay thế |
| SDK/package | Revert dependency và build/deploy lại | Data format và side effects có thể không tương thích |
| Docker base image | Build lại từ base đã kiểm chứng hoặc rollback image digest | Không duy trì bản có lỗ hổng nếu còn cách khắc phục |
| Terraform/Helm | Phân tích plan/diff và state, rollback hoặc roll-forward | Không tự xóa/khôi phục được dữ liệu có trạng thái |
| Platform API | Rollback backend hoặc bật compatibility path | Consumers có thể đã sử dụng capability mới |
| Central policy | Sửa rule/ngoại lệ theo quyền và audit | Không nới bảo vệ bắt buộc thiếu phê duyệt |

Một “rollback” chỉ được coi hoàn tất sau khi kiểm tra **trạng thái thực tế**: CI, registry, deployment hoặc hệ thống policy. Việc revert commit chưa đủ nếu workload vẫn chạy artifact cũ/mới chưa đúng kỳ vọng.

## 15. Bảo mật và các cập nhật bắt buộc

Khi phát hiện lỗ hổng ở dependency hoặc cấu hình mà template cũ đã sinh, tổ chức có hai việc song song:

- Sửa **template nguồn** để không tạo thêm dự án mới có lỗi.
- Xác định **tất cả consumers bị ảnh hưởng** và triển khai bản sửa vào repository/runtime tương ứng.

Đội nền tảng không thể tuyên bố hoàn tất remediation sau khi chỉ làm việc đầu tiên. Ví dụ CVE trong base image cần xây base image an toàn, PR/rebuild các service liên quan và xác minh deployment đã dùng image digest mới.

### Quy trình xử lý advisory

| Giai đoạn | Bằng chứng |
| --- | --- |
| Xác định rủi ro | Advisory, version chịu ảnh hưởng, ngữ cảnh khai thác |
| Sửa nguồn | Template/shared component release và test đạt |
| Phát hiện consumers | Inventory repo/ref/runtime thực sự bị ảnh hưởng |
| Đề xuất nâng | PR, migration tool hoặc kế hoạch policy rollout |
| Xác minh mã nguồn | Merge và CI/build artifact thành công |
| Xác minh runtime | Môi trường liên quan đã deploy component được sửa |
| Đóng sự việc | Đánh giá rủi ro còn lại, ngoại lệ có hạn và audit |

Nếu thay đổi có deadline, cần công bố owner, độ ưu tiên, biện pháp giảm nhẹ tạm thời và quy trình escalation. Có thể áp enforcement trung tâm để ngăn triển khai artifact lỗi thời, nhưng việc làm đó cần kiểm soát tác động và quyền ra quyết định. **PR đã mở** hoặc **PR đã merge** chưa chứng minh mọi môi trường đang chạy bản an toàn.

### Quy tắc supply chain khi nâng

Pin dependency bằng lockfile, commit SHA hoặc digest phù hợp, chọn nguồn registry đã phê duyệt và kiểm tra provenance khi tổ chức yêu cầu. Tách job verify từ job deploy, hạn chế quyền token/secret, và thực thi policy ở cả bước CI lẫn provider/admission. Migration bot không được chạy mã tùy ý từ repository chưa được tin cậy bằng credential có quyền cao.

## 16. Phân chia trách nhiệm: ai làm bước nào?

Một quy trình nâng cấp hiệu quả cần **một người chịu trách nhiệm cuối cùng cho mỗi quyết định**, dù có nhiều nhóm cùng tham gia.

| Công việc | Template/Platform Team | Service Owner | Security/Policy Owner | SRE/Vận hành (nếu có) |
| --- | --- | --- | --- | --- |
| Phát hành template version mới | Chịu trách nhiệm chính | Góp yêu cầu/kiểm thử | Review các thay đổi liên quan | Tham vấn |
| Bảo trì reusable CI/SDK/module | Chịu trách nhiệm chính | Test và nêu nhu cầu | Review policy/security | Tham vấn |
| Kiểm kê consumers và đề xuất migration | Xây công cụ, mở PR, cập nhật inventory | Xác thực đúng ứng dụng | Đặt ưu tiên khi có rủi ro | Tham vấn |
| Merge thay đổi vào repo ứng dụng | Hỗ trợ kỹ thuật | Chịu trách nhiệm theo quyền repo | Phê duyệt ngoại lệ khi cần | Theo chính sách thay đổi |
| Phát hành ứng dụng sau nâng | Hỗ trợ component | Chịu trách nhiệm chính | Giám sát compliance | Phối hợp rollout/incident |
| Đặt chính sách bắt buộc | Triển khai enforcement | Cung cấp ảnh hưởng | Chịu trách nhiệm quyết định chính sách | Tham vấn |
| Incident do template/shared component | Điều tra và sửa nguồn | Mitigate ở dịch vụ của mình | Hỗ trợ nếu liên quan bảo mật | Phối hợp phục hồi |
| Migration có dữ liệu/infra state | Cung cấp module/tooling và kế hoạch kỹ thuật | Xác nhận tác động ứng dụng | Review rủi ro | Phê duyệt thao tác theo vận hành |

Đây là bảng phân công gợi ý. Một tổ chức nhỏ có thể hợp nhất vai trò. Điều quan trọng là ai chịu trách nhiệm **nguồn lỗi**, ai có **quyền sửa repository** và ai có **quyền triển khai vào môi trường** phải được ghi rõ trước khi chiến dịch cập nhật bắt đầu.

### Hợp đồng chuyển giao sau scaffold

Khi IDP trả về repo mới, nên công bố thêm: template ID/version đã dùng; bộ component refs ban đầu; service owner và support route; chính sách nâng cấp được áp dụng; cách nhận PR cập nhật; nơi xem trạng thái phiên bản đã hỗ trợ và ngoại lệ. Nếu các dữ liệu này chỉ nằm trong đầu người tạo template, việc duy trì dài hạn sẽ thất bại.

## 17. Trình bày trạng thái trong service catalog và developer portal

Developer portal nên giúp người dùng hiểu khác biệt giữa “template hiện có bản mới” và “dịch vụ này cần hành động”. Có thể phân biệt các trạng thái:

| Trạng thái hiển thị | Ý nghĩa | Việc developer cần làm |
| --- | --- | --- |
| **Template updated** | Nền tảng đã phát hành bản template mới cho dự án tạo tiếp theo | Đọc release note; repo cũ chưa nhất thiết cần thay |
| **Upgrade available** | Repo đang dùng component cũ hơn bản được hỗ trợ | Review PR/guide và lên lịch nâng |
| **Upgrade recommended** | Có lợi ích reliability/DX đáng kể | Ưu tiên theo nhu cầu đội và support window |
| **Action required** | Policy/security/support deadline yêu cầu remediation | Xử lý đúng hạn hoặc xin ngoại lệ được phê duyệt |
| **PR pending** | Đã có đề xuất nhưng chưa merge | Review CI, diff và ownership |
| **Source updated** | Repo đã merge version/ref mới | Xác minh build và deployment liên quan |
| **Runtime verified** | Môi trường đã được đọc lại và xác nhận dùng bản mong muốn | Đóng việc theo phạm vi môi trường |
| **Unknown** | Inventory thiếu hoặc đã cũ | Cập nhật inventory, không suy đoán đã đạt |

**Không nên dùng badge “up to date” dựa duy nhất vào `template.lock.yaml`.** Nó thể hiện nguồn scaffold, còn tình trạng bảo mật và support phụ thuộc các ref hiện tại và artifact đang chạy.

Một trang service catalog có thể hiển thị:

~~~text
Service: orders-api
Owner: group:default/team-checkout
Created from: node-http-service@2.1.0
Latest template for new services: 2.2.0

CI workflow: node-ci@3.2.0
Recommended CI: node-ci@3.4.0
Upgrade: PR #123, waiting for service-owner review

Production artifact: digest D1 (observed 2026-12-01)
Security remediation: pending runtime verification

Next action:
Review CI upgrade, merge after tests, deploy and verify runtime.
~~~

Mọi phiên bản, số PR và digest trong ví dụ đều giả lập. Trong hệ thống thật, portal phải link tới nguồn dữ liệu đáng tin cậy, hiển thị thời điểm quan sát và có cơ chế refresh khi trạng thái thay đổi.

## 18. Đo chất lượng hai vòng đời bằng các chỉ số khác nhau

Đội nền tảng cần đo **chất lượng dự án mới sinh** và **khả năng cập nhật đội dự án cũ** riêng biệt.

| Chỉ số | Phản ánh điều gì | Gợi ý phân đoạn |
| --- | --- | --- |
| Template create success rate | Khả năng scaffold đúng hợp đồng | Template version, workload |
| Time to first green build | Dự án mới có sẵn sàng phát triển không? | Runtime, CI version |
| New-template adoption | Bao nhiêu repo mới dùng version mới | Tổ chức/đội, thời gian |
| Consumer coverage | Bao nhiêu repo có thể xác định component refs | Catalog owner, workload |
| Upgrade PR success rate | Đề xuất nâng có chạy xanh không | Component/version, migration type |
| Median upgrade lead time | Từ release/advisory đến bản nâng được áp dụng | Độ ưu tiên, môi trường |
| Production remediation time | Từ advisory đến runtime liên quan xác minh an toàn | CVE/risk class, service |
| Unsupported version count | Có bao nhiêu consumers dùng version hết hỗ trợ | Component, owner, deadline |
| Post-upgrade incident rate | Nâng có gây lỗi hoặc rollback không? | Release cohort, runtime |
| Developer support tickets | Ma sát khi tạo mới và khi nâng cấp | Tách ticket create/upgrade |

Một template mới có thể đạt tỷ lệ tạo thành công rất cao, nhưng hàng trăm repo cũ vẫn dùng component lỗi thời. Hai chỉ số này đều quan trọng nhưng giải quyết các vấn đề khác nhau.

Nếu upgrade bot tạo PR cho 95% repo mà chỉ 30% được merge, cần xem conflict, CI flakiness, migration complexity hoặc quyền owner, thay vì chỉ tăng tần suất nhắc. Nếu PR merge nhanh nhưng runtime remediation chậm, cần cải thiện release orchestration và tracking trạng thái deployment.

## 19. Tình huống tổng hợp: từ template v2.1 lên v2.2 và cập nhật `orders-api`

**Bối cảnh:** đội Checkout tạo `orders-api` từ template `node-http-service@2.1.0`. Repo đang dùng `node-ci@3.2.0` và `@example/telemetry-node@1.4.2`; production chạy image digest `D1`. Platform phát hành template `2.2.0`, đồng thời cung cấp CI `3.4.0`, SDK telemetry `1.5.0` và Dockerfile mới sửa vấn đề quyền container.

### Phân tích từng thay đổi

**Bước 1 — Nâng template nguồn.** Platform kiểm tra fixture, build/test repo mới, policy và sandbox; phát hành `2.2.0` vào template registry. Những lần tạo project mới nhận CI/SDK/Dockerfile được cập nhật. **Repo `orders-api` vẫn như trước.**

**Bước 2 — Kiểm kê repo cũ.** Inventory xác nhận `orders-api` đang khai báo CI `3.2.0`, SDK `1.4.2` và Dockerfile cũ. Đội nền tảng không suy đoán tình trạng production chỉ dựa vào template gốc; đọc dữ liệu từ source và deployment.

**Bước 3 — Ưu tiên rủi ro.** Policy mới cấm container chạy root theo điều kiện môi trường. Đây là hạng mục cần xử lý trong phạm vi bắt buộc. Việc cải tiến README chỉ là khuyến nghị. Nâng SDK có thể là khuyến nghị hoặc bắt buộc tùy ảnh hưởng thực tế.

**Bước 4 — Tạo PR.** Bot mở PR cập nhật Dockerfile và CI ref; PR dependency nâng SDK/lockfile được tách hoặc gom theo chiến lược kiểm thử có kiểm soát. Mỗi PR nêu lý do, diff, ảnh hưởng, plan và cách revert.

**Bước 5 — Kiểm định repo thực.** CI chạy build/test, kiểm tra chính sách, container smoke, telemetry compatibility. CODEOWNERS gửi PR tới `team-checkout`. Nếu Dockerfile đã có customization, bot trình bày conflict và không ghi đè bằng bản template.

**Bước 6 — Merge và triển khai.** Đội Checkout review, merge theo quyền và release image mới `D2`; production rollout canary và kiểm tra health/latency/error. Việc merge PR **chưa đủ** để xác nhận bản image production đã thay.

**Bước 7 — Đọc lại runtime.** Inventory xác nhận môi trường production chạy image `D2`, không dùng quyền bị cấm và đã qua kiểm tra. Chỉ đến đây việc remediation cho production được đóng.

**Bước 8 — Bảo trì tiếp.** `template.lock.yaml` vẫn có thể ghi `2.1.0` là nguồn khởi tạo. CI/SDK/Dockerfile hiện hành được theo dõi qua repository và deployment. Khi có `2.3.0`, quy trình đánh giá tác động lại được chạy từ trạng thái thực tế của repo.

### Câu hỏi tự kiểm tra

1. Platform phát hành `2.2.0` nhưng `orders-api` vẫn pin CI `3.2.0`. Có thể báo dự án đã nâng template chưa? Phải mô tả trạng thái ra sao?
2. Một service sinh từ `2.1.0` đã tự nâng SDK mới hơn cả bản mặc định của `2.2.0`. Nên đề xuất PR dựa vào `templateVersion` hay lockfile hiện hành?
3. Workflow CI chung dùng nhánh `main` thay vì commit SHA. Khi platform sửa workflow, repo cũ có thể bị ảnh hưởng lúc nào?
4. Một PR đã merge Dockerfile an toàn hơn nhưng production vẫn chạy image cũ. Việc khắc phục security đã hoàn thành ở mức nào?
5. Tại sao nâng Terraform module có thể cần plan/diff và phê duyệt riêng, kể cả khi template release CI xanh?
6. Ai chịu trách nhiệm hỗ trợ codemod, ai review business behavior và ai có quyền deploy production?

## 20. Checklist thực hành cho Platform Team và Service Owner

### Trước khi phát hành template version mới

- [ ] Định nghĩa rõ nội dung, output contract, compatibility và versioning của template.
- [ ] Có fixture, kiểm thử render, build/test dự án sinh, policy và sandbox end-to-end phù hợp.
- [ ] Changelog nói rõ thay đổi áp dụng cho dự án mới và khuyến nghị cho repo cũ.
- [ ] Reusable workflow, SDK, chart/module được pin và phát hành có owner.
- [ ] Đã đánh giá có lỗi security/reliability cần backport hoặc migration hay không.

### Khi nâng repository đã sinh trước đó

- [ ] Có inventory nguồn template, ref dependency hiện hành, owner và trạng thái runtime.
- [ ] Thay đổi được phân loại bắt buộc, khuyến nghị hoặc tùy chọn theo tiêu chí có thể giải thích.
- [ ] PR/codemod giữ customization hợp lệ, xử lý conflict thay vì tự ghi đè.
- [ ] Repo thật chạy build, test, security/policy và integration checks sau thay đổi.
- [ ] Với IaC hoặc dữ liệu có trạng thái, đã đánh giá plan/diff, backup và thứ tự triển khai.
- [ ] Người có quyền đã review và phê duyệt; có canary, rollback/roll-forward phù hợp.
- [ ] Tình trạng source, artifact và runtime được theo dõi riêng; có bằng chứng cho kết luận hoàn tất.
- [ ] Ngoại lệ, deadline, owner và hỗ trợ được ghi trong hệ thống có thể truy vết.

**Điểm cốt lõi:** nâng phiên bản project template là **thay đổi cách tạo dự án tiếp theo**; nâng dự án đã sinh là **một công việc migration và phát hành riêng trên sản phẩm đang có chủ sở hữu**. Internal Developer Platform cần phục vụ cả hai vòng đời bằng hợp đồng minh bạch, công cụ cập nhật có kiểm chứng và trải nghiệm developer dễ hiểu. Chỉ khi kiểm kê đúng trạng thái nguồn và runtime, tổ chức mới có thể cải thiện golden path mà không làm gián đoạn các đội đang vận hành dịch vụ.
