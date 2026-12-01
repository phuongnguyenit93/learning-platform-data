# Tham chiếu thành phần dùng chung thay vì sao chép mọi nội dung vào dự án

## 1. Tại sao project template không nên sao chép mọi thứ?

Trong một **Internal Developer Platform (IDP)** được xây dựng như sản phẩm nội bộ, một lập trình viên chọn template để tạo dịch vụ và nhận lại repository, pipeline, thông tin service catalog, cấu hình triển khai cùng những mặc định có thể vận hành. Mục tiêu là tạo ra **golden path** đủ tốt để đội ứng dụng bắt đầu phát triển nhanh mà vẫn tuân thủ chính sách bảo vệ của tổ chức.

Cách đơn giản nhất để tạo template là gom mọi file đang hoạt động trong một dự án mẫu rồi sao chép sang dự án mới. Cách đó phù hợp để khởi đầu một proof of concept, nhưng sẽ trở nên đắt đỏ khi có hàng chục hoặc hàng trăm dịch vụ:

- Mỗi repository mang một bản sao logic CI, rule kiểm thử, module logging hoặc manifest triển khai.
- Sửa lỗi bảo mật ở một bản không tự sửa được các bản khác.
- Các đội chỉnh khác nhau làm xuất hiện nhiều phiên bản quy trình không thể truy vết.
- Đội nền tảng phải phát hàng loạt pull request và điều tra xem bản nào đã cập nhật.
- Người tạo dịch vụ khó phân biệt phần nào được phép sửa, phần nào là tiêu chuẩn do nền tảng sở hữu.

**Chiến lược phù hợp hơn là tạo ít nội dung cục bộ cần thiết và tham chiếu đến thành phần dùng chung được quản lý có phiên bản.** “Tham chiếu” có thể là gọi reusable CI workflow, khai báo dependency thư viện, dùng Terraform module/Helm chart, tích hợp API của platform hoặc áp dụng policy trung tâm. Mỗi hình thức có cách kiểm soát version và vòng đời khác nhau; không thể gom tất cả thành một đường dẫn `latest`.

### Một ví dụ để hình dung

Giả sử tổ chức có 80 dịch vụ Node.js. Chúng cùng dùng pipeline kiểm định gồm install, lint, test, build và dependency scan. Nếu template sao chép 150 dòng CI vào 80 repository, một lần sửa policy có thể cần 80 PR và 80 lần kiểm chứng. Nếu mỗi repository gọi **một reusable workflow có version được pin**, đội nền tảng duy trì logic ở một chỗ, còn từng dịch vụ chọn thời điểm nâng cấp bằng pull request thay đổi phiên bản tham chiếu.

Tuy nhiên, không nên gom mã nghiệp vụ của 80 dịch vụ vào một thư viện chung. Cùng một nguyên tắc dùng lại không có nghĩa mọi thứ đều phải phụ thuộc tập trung: ranh giới sở hữu và tốc độ thay đổi phải quyết định nơi đặt từng thành phần.

### Kết quả học tập

Sau bài học, bạn có thể:

1. Phân biệt mã/file nên sinh trực tiếp với thành phần nên tham chiếu.
2. Chọn cơ chế reuse đúng cho CI/CD, SDK, hạ tầng, policy, tài liệu, catalog và observability.
3. Thiết kế tham chiếu có phiên bản, nguồn tin cậy, trách nhiệm sở hữu và cách cập nhật.
4. Giải thích tác động của dependency chung đến bảo mật, khả dụng, tính tự chủ và phạm vi lỗi.
5. Xây quy trình kiểm thử, rollout, migration và đo chất lượng một thư viện thành phần nền tảng.

## 2. Quyết định dựa trên quyền sở hữu và tần suất thay đổi

Trước khi thêm file vào skeleton, hãy đặt bốn câu hỏi: **ai sở hữu**, **ai được thay đổi**, **thay đổi ở bao nhiêu dự án**, và **điều gì xảy ra khi thành phần không khả dụng**?

| Nội dung | Thường nên làm | Lý do |
| --- | --- | --- |
| Entry point, domain model, business logic | Sinh bộ khung cục bộ | Đội sản phẩm có toàn quyền phát triển độc lập |
| README giới thiệu dịch vụ, runbook riêng | Sinh tài liệu cục bộ; liên kết hướng dẫn chuẩn | Nội dung gắn với ngữ cảnh và owner của dịch vụ |
| `catalog-info.yaml` với tên, owner, dependency | Sinh metadata cục bộ theo schema chuẩn | Dữ liệu thực thể riêng; catalog trung tâm thu nhận |
| Quy trình CI phổ biến theo ngôn ngữ | Gọi reusable workflow được version hóa | Sửa một nguồn, cập nhật có kiểm soát |
| Thư viện tracing/logging chuẩn | Dùng package đã phát hành, lock dependency | Thống nhất instrumentation, cho phép nâng cấp |
| Cấu trúc resource triển khai chuẩn | Tham chiếu module Terraform hoặc Helm chart | Kiểm soát guardrail và tránh lặp manifest |
| Secret, identity, quota, quyền tạo tài nguyên | Gọi dịch vụ chính sách/cấp phát trung tâm | Cần kiểm soát server-side, không dựa vào file tự khai |
| Dashboard và alert chuẩn | Tham chiếu bộ dashboard/alert-as-code do nền tảng quản lý | Tránh copy các truy vấn khó bảo trì |
| Tệp cấu hình riêng như port, timeout hợp lệ | Sinh giá trị cục bộ trong giới hạn policy | Cho phép điều chỉnh theo workload |
| Version và provenance đã dùng để tạo dự án | Ghi metadata cục bộ | Có thể truy vết và lập kế hoạch cập nhật |

Đây là các **mặc định thiết kế**, không phải luật bất biến. Một hệ thống offline có thể cần vendor một phần dependency; một dịch vụ có yêu cầu đặc biệt có thể cần pipeline riêng được phê duyệt. Ngoại lệ phải ghi rõ lý do, người duyệt và cách duy trì.

### Hai trục ra quyết định

**Trục thứ nhất: chính sách tập trung hay hành vi riêng?** Policy an ninh, quyền registry và quy tắc đăng ký tài nguyên cần được nền tảng kiểm soát. Logic tính thuế, đặt hàng hoặc nghiệp vụ khách hàng thuộc đội ứng dụng.

**Trục thứ hai: thay đổi được phép tự động lan truyền hay phải có xác nhận?** Một cập nhật biểu mẫu portal có thể triển khai tập trung. Một thay đổi Terraform module làm đổi security group hoặc quyền database phải được review qua plan trước khi áp dụng cho tài nguyên đã tồn tại.

Không nên đồng nhất “được dùng chung” với “bản mới tự xuất hiện ở mọi môi trường”. **Dùng chung mã nguồn triển khai** và **đồng loạt nâng cấp phiên bản đang chạy** là hai quyết định riêng.

## 3. Năm hình thức tái sử dụng trong Internal Developer Platform

| Hình thức | Ví dụ | Khi nào thực sự được áp dụng? | Rủi ro cần quản lý |
| --- | --- | --- | --- |
| **Generated snapshot** | README, skeleton HTTP, catalog metadata | Một lần khi tạo repo | Bản cũ không tự nhận thay đổi |
| **Build-time dependency** | NPM package telemetry, Terraform module, Helm chart | Khi cài/build/plan theo version đã chọn | Supply chain, version, registry availability |
| **Referenced workflow** | GitHub reusable CI/CD workflow | Mỗi lần CI chạy theo ref đã pin | Thay đổi upstream, quyền và secrets |
| **Runtime platform service** | Secret manager, service discovery, authorization API | Khi ứng dụng vận hành và gọi endpoint | Latency, SLO, outage và phạm vi phụ thuộc |
| **Central policy/control plane** | Quyết định quota, RBAC, allowed regions, admission | Lúc tạo hoặc thay đổi tài nguyên | Khả dụng của control plane, quyết định policy |

Ví dụ: một template tạo `orders-api` có thể **sinh** `src/app.ts` cho đội Checkout chỉnh sửa, **tham chiếu** `platform-node-ci` khi chạy CI, **cài** `@example/telemetry-node` qua lockfile, **gọi** API cấp môi trường phát triển và **tuân theo** chính sách kiểm tra quyền tại backend.

Đừng dùng `git submodule` như giải pháp mặc định cho mọi loại thành phần. Submodule làm repository phụ thuộc thêm vào thao tác clone/init, commit/ref và quyền truy cập; không phù hợp khi dữ liệu phải được đóng gói hoặc API sử dụng đã có cơ chế package/module tốt hơn.

### Ranh giới cần được công bố cho developer

Với từng thành phần, portal hoặc tài liệu template nên nêu: **chức năng**, **owner**, **đường dẫn nguồn**, **cơ chế version**, **cách nâng cấp**, **tương thích**, **phương án hỗ trợ**, và **trường hợp được phép tùy chỉnh**.

Ví dụ thông báo trong catalog template:

> Mẫu HTTP Service sinh mã ứng dụng cho đội sở hữu và sử dụng `node-ci` do Platform Team duy trì. Người dùng có thể thêm job kiểm thử riêng; thay đổi quyền publish hoặc bỏ policy scan phải tuân theo quy trình phê duyệt của tổ chức.

Như vậy developer có thể tự chủ trong phần nghiệp vụ mà không phải sao chép hay tự quản lý mọi quyết định nền tảng.

## 4. Kiến trúc tham chiếu: template mỏng và các thành phần chung

Một mô hình thực tế phân chia ba lớp: **template**, **thư viện chuẩn**, và **dịch vụ nền tảng**.

~~~mermaid
flowchart TB
    A[Developer Portal] --> B[Template Registry]
    B --> C[Scaffolder]
    C --> D[Repository orders-api]
    D --> E[Reusable CI workflow]
    D --> F[Packages & SDK chuẩn]
    D --> G[Terraform module / Helm chart]
    D --> H[Metadata service catalog]
    C --> I[Self-service Provisioning API]
    I --> J[Policy Engine & IAM]
    I --> K[Git/Cloud/Cluster Providers]
    E --> L[Artifact Registry]
    F --> M[Telemetry Collector]
    H --> N[Service Catalog]
~~~

Ở đây đường từ repository sang các thành phần chung có ý nghĩa **phụ thuộc được khai báo theo hợp đồng**. Đường từ scaffolder sang provisioning API có ý nghĩa **thao tác cấp tài nguyên có kiểm tra quyền**, không nhất thiết là tham chiếu file.

### Cây repository được sinh

~~~text
orders-api/
├── .github/
│   └── workflows/
│       └── ci.yml             # Gọi workflow trung tâm có ref cố định
├── src/
│   └── app.ts                 # Mã riêng của đội ứng dụng
├── test/
│   └── health.test.ts         # Kiểm thử riêng
├── docs/
│   └── operations.md          # Runbook của dịch vụ
├── deploy/
│   ├── main.tf                # Tham chiếu module hạ tầng chuẩn
│   └── service-values.yaml    # Giá trị thuộc dịch vụ
├── catalog-info.yaml          # Metadata riêng, đúng schema catalog
├── package.json               # Package SDK được version hóa
├── package-lock.json          # Lock toàn bộ dependency
├── template.lock.yaml         # Nguồn template đã tạo
└── README.md
~~~

Repository không cần chứa mã nguồn của reusable workflow, SDK telemetry hay cả module Terraform. Nhưng **không được chỉ sinh các đường dẫn tham chiếu**: generator phải đảm bảo caller có quyền truy cập, version tồn tại, API tương thích và tài liệu chỉ rõ điểm mở rộng.

## 5. Cơ chế version và bất biến: nền tảng của reuse an toàn

Một tham chiếu có thể là branch, tag, version package, commit SHA, OCI digest hoặc ID của một service API. Chúng có mức bất biến và độ tin cậy khác nhau.

| Cách tham chiếu | Đặc điểm | Khuyến nghị |
| --- | --- | --- |
| Nhánh `main` của thành phần chung | Chạy lần sau có thể dùng code mới | Chỉ dùng khi đã chủ động chấp nhận cập nhật liên tục |
| Tag như `v2` | Dễ đọc, có thể bị di chuyển nếu không bảo vệ | Có kiểm soát tag; vẫn cần hiểu rủi ro thay đổi |
| Full Git commit SHA | Trỏ đến một commit cụ thể | Phù hợp để pin workflow/module theo nguồn đã kiểm duyệt |
| Package version chính xác + lockfile | Khóa dependency đã giải quyết | Cập nhật bằng PR và kiểm tra registry/provenance |
| Container image digest | Xác định image theo nội dung | Phù hợp cho triển khai tái lập |
| Helm chart version + lock/digest nếu hỗ trợ | Chốt chart cùng dependency | Kiểm soát registry, chart version và nội dung |
| API version `/v1` | Hợp đồng dịch vụ, vẫn có triển khai mới | Cần quản lý tương thích, SLO và deprecation |

Ví dụ `node-ci@main` khiến repo tạo hôm nay và repo chạy ngày mai có thể dùng các hành vi CI khác nhau. Ngược lại, pin toàn bộ ref ở một commit cố định tạo khả năng tái lập nhưng cần **quy trình nâng cấp thường xuyên** để không bỏ sót bản vá.

**Quy tắc:** pin phiên bản và tự động hóa việc đề xuất nâng cấp, thay vì thả nổi phiên bản hoặc khóa mãi một ref lỗi thời. Trường hợp có cập nhật bảo mật khẩn cấp, cần có phương án phát hành phiên bản mới và PR hàng loạt, đi cùng kiểm thử/rollout.

### Phân biệt ba loại phiên bản

- **Template version:** bộ khung nào đã được dùng khi tạo dự án.
- **Component version:** workflow, thư viện, chart hoặc module hiện được repo tham chiếu.
- **Contract/API version:** hợp đồng tham số, đầu ra, capability hoặc service API mà từng thành phần phải tuân thủ.

Không nên giả định các loại phiên bản luôn bằng nhau. Một repo tạo từ template `2.1.0` có thể đã cập nhật package telemetry từ `1.4.2` sang `1.5.0` mà không cần tạo lại project.

## 6. Reusable CI workflow thay vì nhân bản pipeline

CI là ứng viên điển hình cho reuse: cùng một language stack thường phải chạy install, lint, test, build, scan và thu thập bằng chứng. Đội nền tảng quản lý workflow chuẩn; các repo ứng dụng chỉ truyền những tham số cần thiết.

### Workflow gọi từ repository ứng dụng

Giả sử tổ chức dùng GitHub Actions và repository `example-org/platform-workflows` chứa workflow hỗ trợ `workflow_call`. File được sinh trong `orders-api/.github/workflows/ci.yml` có thể như sau:

~~~yaml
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
    with:
      node-version: "22"
      run-integration-tests: false
    permissions:
      contents: read
~~~

Commit SHA trên **chỉ là giá trị giả minh họa cấu trúc**, phải thay bằng commit thật đã phê duyệt trong kho workflow trung tâm. Một workflow được gọi cần khai báo `on.workflow_call` và inputs phù hợp, ví dụ:

~~~yaml
name: Node.js CI

on:
  workflow_call:
    inputs:
      node-version:
        type: string
        required: true
      run-integration-tests:
        type: boolean
        default: false

permissions:
  contents: read

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: ${{ inputs.node-version }}
          cache: npm
      - run: npm ci
      - run: npm run lint
      - run: npm test
      - run: npm run build
      - if: ${{ inputs.run-integration-tests }}
        run: npm run test:integration
~~~

Ví dụ trong workflow trung tâm dùng `@v4` để dễ đọc; **khi sử dụng thực tế cần pin action vào SHA được kiểm duyệt** và chọn runner/runtime còn được tổ chức hỗ trợ. Lệnh `npm run test:integration` chỉ được gọi khi repo có script tương ứng; schema template và kiểm thử render phải đảm bảo điều kiện này.

**Lợi ích:** đội ứng dụng nhìn thấy một file CI ngắn; đội nền tảng duy trì logic chung và có thể cung cấp những bản cập nhật được kiểm thử. **Giới hạn:** nếu workflow không còn được chia sẻ cho repo ứng dụng, hoặc quyền token không đủ, pipeline sẽ lỗi. Không truyền toàn bộ secret bằng `secrets: inherit` khi chỉ cần một quyền cụ thể; workflow có đặc quyền publish nên được tách khỏi job kiểm định untrusted PR.

### Tránh tạo workflow “một cỡ cho mọi workload”

Input workflow nên nhỏ và có ý nghĩa: runtime version được hỗ trợ, command test, loại workload hoặc flag integration test. Nếu có hàng chục tham số cho mọi trường hợp, phần reuse có thể đang trở thành abstraction quá rộng. Lúc đó nên tách `node-service-ci`, `frontend-ci`, `library-release` và một số bước chung có thể tái sử dụng.

Với deployment, cần phân biệt job gọi workflow phát hành với **quyết định cho phép triển khai**. Environment protection, quyền cloud, OIDC trust và policy ở phía provider vẫn phải được thực thi; một file YAML kiểm tra tên nhánh không thay thế authorization.

## 7. Dùng package chung cho telemetry, logging và tiện ích kỹ thuật

Cấu hình logging/tracing hoặc các thư viện giao tiếp với platform thường lặp lại giữa các dịch vụ. Thay vì sao chép mã instrumentation vào skeleton, có thể phát hành một package nội bộ được đội nền tảng sở hữu.

Ví dụ `package.json` của `orders-api` khai báo:

~~~json
{
  "name": "@example/orders-api",
  "private": true,
  "scripts": {
    "lint": "eslint .",
    "test": "vitest run",
    "build": "tsc -p tsconfig.json"
  },
  "dependencies": {
    "@example/telemetry-node": "1.4.2"
  }
}
~~~

Version chính xác trong manifest **chưa khóa toàn bộ cây phụ thuộc**; template còn cần sinh một `package-lock.json` tương thích, và CI dùng `npm ci`. Registry nội bộ và cấu hình xác thực nên được quản lý tập trung; không ghi token truy cập package vào `.npmrc` commit lên Git.

Một package telemetry có thể cung cấp API ổn định để cấu hình OpenTelemetry, trace context, correlation ID và quy tắc redaction mặc định. Nó không nên tự thay quyền truy cập dữ liệu của ứng dụng hay ép toàn bộ đội dùng cùng một logger cho mọi nhu cầu. Mọi cập nhật có thể tác động CPU, memory, cardinality và định dạng log; vì vậy cần benchmark, test tương thích và cơ chế rollout.

### Ranh giới của thư viện chung

| Nên nằm trong package nền tảng | Nên nằm trong dịch vụ |
| --- | --- |
| Khởi tạo OTel/HTTP instrumentation đã chuẩn hóa | Span gắn với bước nghiệp vụ riêng |
| Logger cấu trúc và quy tắc loại token mặc định | Thông điệp log có ý nghĩa với domain |
| Retry/backoff primitive có hợp đồng rõ | Chính sách retry theo idempotency của nghiệp vụ |
| HTTP client cấu hình timeout/trace chung | Cách xử lý lỗi của từng downstream |
| SDK gọi API self-service được version hóa | Quyết định thời điểm và tài nguyên cần xin |

Tránh tạo “shared business library” chỉ vì hai dịch vụ có đoạn mã tương tự. Đưa business logic vào thư viện chung tạo coupling phát hành và ownership khó giải quyết; chỉ trừu tượng hóa khi hợp đồng domain thực sự ổn định và có owner.

## 8. Tham chiếu module hạ tầng và cấu hình triển khai chuẩn

Với Terraform, Pulumi, Helm hoặc GitOps, tạo cùng một bản sao manifest lớn trong mọi repo sẽ khiến policy bảo mật, resource limits và network rule phân kỳ. Nền tảng nên cung cấp **module/chart có version** với input đủ giới hạn.

### Ví dụ Terraform module từ repository ứng dụng

~~~hcl
module "http_service" {
  source = "git::https://github.com/example-org/platform-iac.git//modules/kubernetes-service?ref=0123456789abcdef0123456789abcdef01234567"

  service_name = "orders-api"
  owner_team   = "team-checkout"
  environment  = "dev"

  # Các giới hạn hạ tầng vẫn do policy/quota bên ngoài quyết định.
}
~~~

Commit SHA trên là ví dụ; cần thay bằng revision thực sự được phê duyệt. Không được suy ra rằng Terraform module **tự cấp quyền** triển khai hoặc có thể sử dụng mọi cluster: bước plan/apply vẫn chạy trong môi trường được ủy quyền, qua backend/CI có kiểm tra owner, quota, vùng và policy. Mỗi lần nâng version module cần xem `terraform plan` hoặc cơ chế preview tương đương.

### Nếu dùng Helm chart

Ứng dụng có thể giữ `service-values.yaml` riêng, trong khi chart chung do nền tảng phát hành qua OCI registry. Chart cần có version, schema values và hướng dẫn migrate. Thực tế có thể dùng dependency/lock theo công cụ quản lý chart được chọn, nhưng đừng để giá trị `latest` hoặc chart không có provenance vào môi trường production.

Những cấu hình **nên do đội ứng dụng đặt trong phạm vi cho phép** gồm replica trong ngưỡng quota, timeout, cấu hình readiness phù hợp endpoint và một số tham số autoscaling. Những **guardrail không được bỏ qua** gồm privileged container, image registry allowlist, network policy bắt buộc và giới hạn tài nguyên theo môi trường. Enforcement cần được thực thi qua admission/policy hoặc provisioning backend, không chỉ qua file mẫu.

### Khi nào có thể cần copy file hạ tầng?

Khi đội phải chỉnh mô hình tài nguyên đặc thù, một vài manifest local có thể là lựa chọn đúng. Chẳng hạn CronJob có lịch riêng, worker có yêu cầu queue hoặc ingress đặc biệt. Nền tảng vẫn có thể cung cấp **module nhỏ** để tạo các khối chung, trong khi lớp cấu hình ứng dụng được quản lý tại repo.

## 9. Service catalog, tài liệu và policy: nơi nào là nguồn sự thật?

Không phải thành phần dùng chung nào cũng là thư viện code. Với service catalog và quy định tổ chức, điều quan trọng là biết **nguồn sự thật nào có quyền quyết định**.

### Metadata riêng nằm trong repo, schema nằm ở platform

Template có thể sinh `catalog-info.yaml` cho từng dịch vụ:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  title: Orders API
  description: HTTP API cho nghiệp vụ đơn hàng
  annotations:
    github.com/project-slug: example-org/orders-api
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-checkout
~~~

Đây là ví dụ với catalog tương thích Backstage; tổ chức có thể dùng schema khác. File chứa **dữ liệu của riêng dịch vụ**, còn entity schema, quy tắc tên, thuộc tính bắt buộc và quyền đăng ký đến từ catalog/platform. Cần kiểm tra rằng `owner` tồn tại và người yêu cầu được phép tạo dịch vụ cho nhóm đó. Sinh file xong chưa đủ: workflow còn phải đăng ký/đồng bộ và kiểm tra entity xuất hiện thực sự.

### Tài liệu nào nên tham chiếu?

README nên chứa cách chạy/test/deploy của **chính** dịch vụ và các liên kết thực tới catalog, CI, dashboard. Những tài liệu chuẩn như “hướng dẫn truy cập registry”, “quy trình cấp secret”, “chính sách incident” hoặc “cách yêu cầu môi trường” có thể dẫn liên kết đến tài liệu chung được đội nền tảng duy trì.

Chú ý rằng đường link chung có thể đổi, hết quyền truy cập hoặc tài liệu bị xóa. Đội nền tảng cần giữ đường dẫn ổn định, redirect khi đổi cấu trúc và đánh dấu tài liệu có phiên bản/hạn sử dụng phù hợp.

### Policy phải được thực thi ở phía kiểm soát

Không nên sao chép danh sách “team nào được tạo database production” vào mọi template rồi coi đó là chính sách. Self-service API phải hỏi identity/authorization/policy engine ở lúc xử lý yêu cầu; provider hoặc admission controller bảo vệ tài nguyên khi áp dụng.

Pipeline có thể gọi một bước kiểm định policy dùng chung, nhưng bước đó chỉ là **một lớp bảo vệ**. Nếu ai đó bỏ workflow khỏi repo, backend cấp tài nguyên và hạ tầng vẫn phải kiểm tra quyền ở điểm áp dụng. Điều này phân biệt chuẩn hóa qua trải nghiệm developer với **enforcement** thực tế.

## 10. Quản lý ownership, hợp đồng và vòng đời của thành phần chung

Một thư viện thành phần dùng chung là **sản phẩm nền tảng**, cần có catalog, version, support, release process và SLO phù hợp thay vì một kho mã “để dùng tạm”.

| Thuộc tính thành phần | Câu hỏi cần trả lời |
| --- | --- |
| `componentId` | Định danh bất biến, loại và mục đích của thành phần là gì? |
| Owner | Ai review, phát hành và hỗ trợ khi dùng sai hoặc lỗi? |
| Contract | Input/output, schema, version và hành vi có bảo đảm gì? |
| Compatibility | Template nào, runtime nào, platform version nào được hỗ trợ? |
| Distribution | Lấy qua registry, Git ref, OCI, API hay service discovery? |
| Support window | Bao lâu hỗ trợ từng major version; chính sách deprecation? |
| Security | Ai kiểm tra dependency, chữ ký/provenance, CVE, quyền runtime? |
| Recovery | Rollback thế nào, có bản version ổn định trước không? |
| Observability | Sự cố của thành phần chung được phát hiện và quy trách nhiệm ra sao? |

### Hợp đồng tương thích

Đối với API hoặc package có SemVer, **major** thường biểu thị thay đổi không tương thích, **minor** thêm chức năng tương thích, **patch** sửa lỗi tương thích. Nhưng SemVer chỉ hữu ích nếu đội sở hữu thực sự quản lý hợp đồng và kiểm thử tương thích. Chẳng hạn, một bản vá làm thay đổi cấu hình logging hoặc retry có thể ảnh hưởng ứng dụng dù không đổi type signature.

Ví dụ ma trận nên được tổ chức và kiểm thử:

| Template | Shared CI | Telemetry SDK | Module Kubernetes | Kết luận |
| --- | --- | --- | --- | --- |
| HTTP Node 2.x | `node-ci` 3.x | 1.x | 4.x | Phạm vi được hỗ trợ sau kiểm thử |
| Background worker 1.x | `worker-ci` 2.x | 1.x | 4.x | Có kiểm thử riêng về queue/retry |
| Legacy Node 1.x | `node-ci` 1.x | 0.x | 2.x | Đang deprecate, có kế hoạch nâng cấp |

Các version và cặp tương thích trên chỉ để minh họa; không phải khẳng định về bất kỳ platform đang chạy nào.

### Thiết kế version manifest trong repo

Generator có thể sinh metadata nội bộ để biết template và **bộ tham chiếu ban đầu**:

~~~yaml
# platform-dependencies.yaml — schema minh họa do tổ chức tự định nghĩa
schemaVersion: 1
template:
  id: node-http-service
  version: 2.1.0
components:
  ci:
    id: node-ci
    revision: "0123456789abcdef0123456789abcdef01234567"
  telemetry:
    package: "@example/telemetry-node"
    version: "1.4.2"
  infrastructure:
    id: kubernetes-service
    revision: "0123456789abcdef0123456789abcdef01234567"
~~~

Đây **không phải định dạng chuẩn** của GitHub, Backstage, Terraform hay Helm. Nếu tổ chức chọn dùng manifest này, phải có cơ chế kiểm tra nhất quán giữa metadata và file CI/`package-lock.json`/`main.tf`. Tránh biến manifest thành nguồn thông tin thứ hai dễ bị lệch. Có thể chỉ dùng nó làm index và lấy bản version thật từ các file khai báo đã tồn tại.

## 11. Kiểm soát blast radius và sự cố của dependency tập trung

Tái sử dụng giảm duplication nhưng tăng sự phụ thuộc vào thành phần chung. **Một lỗi ở central workflow hoặc module có thể ảnh hưởng nhiều repo**, đặc biệt nếu mọi nơi tham chiếu nhánh thay đổi liên tục.

| Rủi ro | Kịch bản | Biện pháp thiết kế |
| --- | --- | --- |
| Breaking change | Workflow mới đổi tên input, CI repo cũ lỗi | Version contract, compatibility test, phased rollout |
| Availability | Registry private hoặc repo chung không truy cập được | SLO, quyền service identity, cache/mirror được kiểm soát |
| Supply chain | Package chung hoặc workflow bị sửa độc hại | Trusted source, code review, pin immutable ref, provenance/scans |
| Privilege escalation | Reusable workflow có quyền token quá rộng | Quyền tối thiểu, tách jobs có credential, environment protection |
| Dependency confusion | Tên package nội bộ bị resolve sang registry công khai | Scoped registry, lockfile, cấu hình nguồn package được kiểm soát |
| Global rollback | Chart mới gây lỗi nhiều deployment | Pin version, canary, rollback theo cohort và kiểm tra plan |
| Hidden coupling | Thay đổi SDK logging ảnh hưởng performance app | Test integration, benchmark, thông báo thay đổi |
| Stale reference | Repo đã nhiều tháng không nâng cấp | Inventory, dependency update PR, báo cáo support window |

### Phạm vi lỗi theo mô hình tham chiếu

Nếu CI gọi workflow bằng SHA cố định, phát hành phiên bản workflow mới **không đổi hành vi của repo cũ**. Phạm vi lỗi nằm ở những repo chủ động nâng ref mới. Nếu dùng nhánh trôi, các lần chạy tiếp theo có thể bị tác động đồng thời.

Nếu thư viện chung được đóng gói trong image và pin bởi lockfile, việc publish bản SDK mới **không tự thay image đang chạy**. Nếu ứng dụng gọi một **runtime platform service**, triển khai của service dùng chung có thể tác động trực tiếp tới tất cả caller ngay khi rollout, nên cần khả năng chịu lỗi và quản lý tương thích chặt hơn.

Phân biệt rõ các kiểu phụ thuộc giúp xác định đúng mức SLO, rollback và phạm vi ảnh hưởng khi quyết định dùng chung.

### Không dùng “sao chép làm dự phòng” một cách tùy tiện

Khi lo ngại mất kết nối registry, thay vì copy thư viện lên hàng trăm repo và tạo thêm divergence, có thể dùng artifact cache/mirror, SBOM, nguồn phát hành tin cậy, image registry dự phòng hoặc hỗ trợ build offline có kiểm soát. Nếu bắt buộc vendor dependency vì môi trường air-gapped, cần công bố owner, phiên bản và quy trình nhận bản vá.

## 12. Thử nghiệm và rollout thay đổi của shared component

Thành phần chung phải được kiểm thử ở **hai phía**: kiểm thử chính nó và kiểm thử dưới các template/repository tiêu thụ nó. Một pull request qua unit test trong repo workflow chưa chứng minh các dịch vụ đang dùng workflow sẽ chạy được.

### Kiểm thử nhiều tầng

| Tầng | Ví dụ cần xác minh |
| --- | --- |
| Contract test | Reusable workflow chấp nhận các inputs đã công bố, không đổi output ngoài kế hoạch |
| Render test | Template sinh đúng ref, file hợp lệ, không có placeholder |
| Consumer smoke test | Repo HTTP mới cài, lint, test, build chạy được với workflow phiên bản mới |
| Compatibility test | Node, package manager, workload và các template được hỗ trợ vẫn hoạt động |
| Security test | Quyền CI tối thiểu, không lộ credential, module hạ tầng không vượt policy |
| Integration test | Catalog, registry và provisioning kết nối đúng định danh/owner |
| Failure test | Không truy cập registry, timeout provider, ref sai, rollback và retry hợp lý |
| Upgrade test | PR đổi version từ bản hiện tại sang bản mới và chạy đầy đủ kiểm định |

### Kế hoạch phát hành theo cohort

1. Đội nền tảng phát hành thành phần mới trên nguồn được phê duyệt; lưu changelog và compatibility matrix.
2. Chạy test trực tiếp trên vài **golden repositories** đại diện cho HTTP service, worker, frontend hoặc stack được hỗ trợ.
3. Đề xuất PR nâng ref cho một nhóm canary; theo dõi tỷ lệ CI xanh, độ trễ, lỗi deployment và cảnh báo mới.
4. Khi thành công, mở rộng rollout qua các nhóm repo với lịch phát hành và kênh rollback rõ.
5. Ghi nhận repo chưa nâng cấp và nguyên nhân: không tương thích, owner chưa phản hồi hay cần migration lớn.
6. Chỉ deprecate version cũ khi có đường nâng cấp và thời hạn hỗ trợ được công bố.

Đối với Terraform/Helm, ngoài CI còn phải có **plan/diff** và phê duyệt theo môi trường. Với SDK, cần kiểm tra dấu vết runtime: lỗi, độ trễ, CPU, heap, số lượng telemetry hoặc mức log. Với service API dùng chung, cần canary và bảo vệ tương thích ngay ở phía nhà cung cấp, vì client không thể chọn “commit backend cũ” giống workflow đã pin.

### Mẫu kiểm tra tiêu thụ đơn giản

~~~text
Given:  orders-api được sinh bằng node-http-service@2.1.0
And:    dùng node-ci đã pin tại revision R1
When:   đội nền tảng đề xuất nâng lên R2
Then:   CI workflow được parse và gọi đúng contract inputs
And:    lint, test, build của repo được sinh đều chạy thành công
And:    token cấp cho job verify chỉ có quyền được phép
And:    không có thay đổi bất ngờ ở artifact và rule bảo mật
And:    PR cập nhật ref từ R1 sang R2 có thể review/rollback
~~~

## 13. Chuyển đổi từ “copy tất cả” sang thành phần tham chiếu

Nhiều tổ chức đã có hàng chục repo sinh theo mẫu cũ. Việc chuyển sang dùng component chung cần lộ trình có thể kiểm chứng; không nên sửa template rồi kỳ vọng các repository cũ tự cập nhật.

**Bước 1 — Kiểm kê.** Tìm các bản sao CI, Dockerfile, Helm manifest, OTel configuration và package kỹ thuật lặp lại. Xác định thực tế khác nhau giữa các repo: đâu là customization có chủ đích, đâu là drift tình cờ.

**Bước 2 — Chọn phần có hợp đồng ổn định.** Bắt đầu từ CI verification hoặc module telemetry có đầu vào/đầu ra nhỏ, owner rõ và có test. Tránh ưu tiên logic nghiệp vụ chỉ vì nhìn giống nhau.

**Bước 3 — Phát hành component có version.** Định nghĩa contract, viết tài liệu, cung cấp version bất biến, test compatibility và kênh hỗ trợ. Chưa xóa bản copy trong repo ứng dụng.

**Bước 4 — Thử nghiệm từng repo.** Đổi một repo canary sang workflow/package/module tham chiếu; chạy pipeline và kiểm tra hành vi thực. Với infra, so sánh kế hoạch thay đổi và chỉ apply khi được phê duyệt.

**Bước 5 — Tạo pull request có giải thích.** PR nên chỉ rõ phần code bị bỏ, ref thay thế, phiên bản, ảnh hưởng, kết quả test và cách rollback. Không dùng script xóa hàng loạt manifest của đội sản phẩm mà chưa phân tích customization.

**Bước 6 — Cập nhật template mới.** Khi cách dùng component đã ổn định, đổi skeleton/generator để dự án tạo sau này sử dụng mô hình mới; bổ sung test ngăn copy quay trở lại.

**Bước 7 — Quản lý lifecycle.** Đo repo đã migrate, phiên bản còn được hỗ trợ, số bản copy còn sót và các lỗi sau nâng cấp. Có chính sách ngoại lệ cho môi trường đặc biệt.

### Bản đồ trách nhiệm khi migration

| Công việc | Platform Team | Application Team |
| --- | --- | --- |
| Thiết kế hợp đồng CI/module | Chịu trách nhiệm chính | Góp yêu cầu, test khả năng sử dụng |
| Phát hành/patch component | Xây dựng, review, tài liệu | Đánh giá ảnh hưởng với app |
| Đề xuất PR nâng version | Tự động hóa và giải thích thay đổi | Review/merge theo quy trình của đội |
| Kiểm tra ứng dụng, runtime | Cung cấp test harness và quan sát | Chạy kiểm thử nghiệp vụ, chịu trách nhiệm kết quả |
| Incident do component chung | Điều tra/rollback phía platform | Đánh giá dịch vụ và phối hợp giảm ảnh hưởng |
| Thay đổi behavior riêng | Cung cấp extension point an toàn | Quyết định, triển khai và bảo trì |

## 14. Đo trải nghiệm và chất lượng sản phẩm nền tảng

Giảm số dòng code copy chỉ là lợi ích kỹ thuật. IDP phải đánh giá xem developer có thật sự tạo dịch vụ nhanh hơn, vận hành ít lỗi hơn và cập nhật tiêu chuẩn dễ dàng hơn hay không.

| Chỉ số | Cách đo | Tín hiệu cần chú ý |
| --- | --- | --- |
| Time to first green build | Từ khi tạo repo đến CI xanh đầu tiên | Reuse có làm khởi tạo phức tạp? |
| Tỷ lệ template thành công | Số lần cấp phát thành công / yêu cầu hợp lệ | Lỗi do ref, quyền registry hay scaffolder |
| Số repo trên mỗi version | Inventory tham chiếu CI/SDK/module | Có repo mắc kẹt ở bản hết hỗ trợ? |
| Median upgrade lead time | Từ bản chung phát hành đến repo tiêu thụ cập nhật | Mức trưởng thành của cập nhật có kiểm soát |
| Tỷ lệ upgrade PR xanh | PR nâng component qua toàn bộ kiểm định | Chất lượng tương thích, regression |
| Thời gian khôi phục khi component lỗi | Phát hiện, rollback và phục hồi | Hiệu quả quản lý blast radius |
| Ticket theo 100 lần tạo/nâng cấp | Hỗ trợ và sự cố liên quan component | Component chung có dễ hiểu/dễ dùng? |
| Tỷ lệ ngoại lệ | Repo bỏ golden path với lý do được ghi nhận | Abstraction có đáp ứng nhu cầu thật? |

Gắn telemetry vận hành với `templateVersion`, `componentId`, `componentVersion`, `operationId` và trạng thái ở mức phù hợp. Tránh thu thập token, bí mật hoặc dữ liệu cá nhân trong log. Kết hợp số liệu với phỏng vấn developer: nâng workflow có khó không, tài liệu đủ rõ không, có extension point khi cần khác chuẩn không?

Một thành phần dùng chung tốt **giảm số chỗ phải sửa khi bảo trì** mà vẫn giữ cho mỗi đội khả năng phát triển dịch vụ theo nhu cầu nghiệp vụ.

## 15. Tình huống thực hành: thiết kế `orders-api` theo mô hình reuse

**Bối cảnh:** đội Checkout muốn tạo `orders-api` trên platform Kubernetes nội bộ. Đội nền tảng đã có reusable workflow `node-ci`, package telemetry và module `kubernetes-service`. Template cần tạo repo sử dụng các thành phần đó.

**Quyết định kiến trúc:**

- Sinh `src/`, `test/`, `README.md`, `docs/operations.md` riêng cho `orders-api`.
- Sinh `.github/workflows/ci.yml` chỉ gọi reusable `node-ci` với commit pin.
- Thêm package `@example/telemetry-node` theo version chính xác và lockfile; render `service.name=orders-api` khi runtime khởi tạo.
- Sinh `deploy/main.tf` gọi module đã duyệt theo ref bất biến, kèm cấu hình riêng cho môi trường.
- Sinh `catalog-info.yaml` với owner có thực; đăng ký catalog sau khi tạo repo thành công.
- Giữ policy quyền/region/quota tại self-service API và hạ tầng, không coi file template là nơi cấp quyền.
- Lưu template version, component refs và kết quả các bước để theo dõi và hỗ trợ nâng cấp.

**Quy trình nghiệm thu:** developer tạo project qua portal, clone repo, chạy test, mở PR và xác nhận CI gọi đúng workflow phiên bản đã pin. Nền tảng kiểm tra catalog entity/owner, quyền repository, plan hạ tầng, metadata telemetry và khả năng build. Khi cần nâng workflow từ `R1` lên `R2`, một PR chỉ thay ref tại đúng nơi khai báo và chạy lại consumer tests.

### Checklist thiết kế project template dùng thành phần chung

- [ ] Đã phân loại phần riêng của ứng dụng, phần chung về kỹ thuật, phần policy và phần runtime service.
- [ ] Mỗi thành phần dùng chung có owner, tài liệu, version/contract và kênh hỗ trợ rõ ràng.
- [ ] Workflow, package, module và image dùng cơ chế pin/version phù hợp; không trôi theo `latest` một cách vô thức.
- [ ] Repository được sinh có các file tối thiểu và các reference đều trỏ nguồn được phép sử dụng.
- [ ] CI/cấp hạ tầng thực thi quyền tối thiểu và policy server-side; không phụ thuộc hoàn toàn vào file repo.
- [ ] Có kiểm thử render, consumer compatibility, failure case, upgrade, rollback và provenance.
- [ ] Đã kiểm soát quyền registry, network, supply chain và các rủi ro dependency tập trung.
- [ ] Có kế hoạch migration repo cũ, thay đổi theo cohort và xử lý ngoại lệ.
- [ ] Đo được thời gian tạo dịch vụ, thành công lần đầu, độ trễ nâng cấp và phạm vi ảnh hưởng sự cố.

Trong một Internal Developer Platform trưởng thành, **project template là nơi lắp ráp các hợp đồng đã được chuẩn hóa**: sinh mã cần thiết cho dịch vụ, khai báo tham chiếu đến những năng lực dùng chung và gọi các hệ thống cấp tài nguyên có kiểm soát. Thiết kế này vừa tránh nhân bản nội dung nền tảng sang mọi dự án, vừa giữ được quyền tự chủ, khả năng tái lập và trách nhiệm vận hành rõ ràng của từng đội.
