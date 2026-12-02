# Sinh pipeline, tài liệu, thông tin catalog và cấu hình quan sát mặc định

## 1. Mục tiêu của bộ khung dự án trong Internal Developer Platform

Khi một lập trình viên bấm **Create service** trong Internal Developer Platform (IDP), việc tạo thành công một kho mã mới chưa đủ để gọi đó là trải nghiệm tự phục vụ hoàn chỉnh. Dịch vụ cần biết **kiểm thử và phát hành ở đâu**, **cách chạy và xử lý sự cố**, **ai sở hữu**, và **cách nhìn thấy trạng thái của nó khi đang hoạt động**.

Bốn nhóm sản phẩm đầu ra quan trọng từ project template là:

1. **Pipeline:** tự động hóa kiểm tra, build, phát hành và triển khai qua golden path.
2. **Tài liệu:** hướng dẫn khởi động, cấu hình, sử dụng, thay đổi và xử lý sự cố.
3. **Service catalog:** khai báo danh tính, chủ sở hữu, vòng đời và liên kết của dịch vụ.
4. **Quan sát mặc định (observability):** cấu hình thu thập logs, metrics, traces và cách truy cập dashboard, cảnh báo.

Bốn nhóm này phải thống nhất với nhau. Nếu repo có tên `orders-api` nhưng CI tạo image `order-service`, catalog ghi owner không tồn tại và dashboard tìm `checkout-api`, lập trình viên sẽ phải sửa thủ công dù template có vẻ đã “chạy thành công”.

Bài học này tập trung vào cách **thiết kế và sinh các đầu ra đó như một hợp đồng thống nhất**, đồng thời kết nối chúng với service catalog, self-service API, chính sách bảo vệ và vận hành nền tảng. Ví dụ xuyên suốt sử dụng dịch vụ HTTP `orders-api` do nhóm `team-checkout` sở hữu. Tên hệ thống, tên tổ chức Git và địa chỉ bên dưới chỉ là minh họa.

### Kết quả học tập

Sau bài học, bạn có thể giải thích hoặc thực hiện:

- Thiết kế danh sách artifact bắt buộc cho một loại template.
- Sinh pipeline CI có quyền tối thiểu, sử dụng dependency lockfile và tách rõ các bước có đặc quyền.
- Sinh README, hướng dẫn vận hành và tài liệu liên hệ có giá trị ngay khi repo được tạo.
- Sinh metadata catalog hợp lệ, kết nối đúng owner và đăng ký entity đáng tin cậy.
- Sinh cấu hình telemetry có cùng định danh dịch vụ, ngăn rò rỉ dữ liệu và kiểm soát cardinality.
- Kiểm thử đầu ra từ template và xử lý workflow tạo dự án bị lỗi một phần.

## 2. Xem bộ file sinh ra như một hợp đồng đầu ra

Với mỗi loại template, đội nền tảng nên công bố **output contract**: file nào bắt buộc, file nào có điều kiện, hệ thống nào sẽ sử dụng nó và điều kiện nghiệm thu. Việc này giúp portal mô tả chính xác điều người dùng nhận được sau khi yêu cầu hoàn thành.

| Nhóm | Đầu ra điển hình | Hệ thống tiêu thụ | Điều kiện nghiệm thu |
| --- | --- | --- | --- |
| CI | `.github/workflows/ci.yml`, lockfile, scripts test/build | Git hosting + CI runner | Workflow hợp lệ và build xanh từ repo mới |
| CD | Manifest/deploy config, workflow phát hành hoặc tham chiếu GitOps | CD controller/registry | Không triển khai với đặc quyền ngoài policy |
| Tài liệu | `README.md`, `docs/operations.md`, `docs/configuration.md` | Developer, on-call, portal | Hướng dẫn có thể làm theo, không có link giả |
| Catalog | `catalog-info.yaml` hoặc metadata tương đương | Service catalog | Entity có thể truy vấn, owner hợp lệ |
| Quan sát | Cấu hình OTel/SDK, log format, dashboard/alert links | Collector, metrics/log/tracing backend | Service được nhận diện thống nhất, dữ liệu nhạy cảm được bảo vệ |
| Dấu vết nguồn | `template.lock.yaml` hoặc metadata phiên bản | IDP, công cụ nâng cấp | Biết template và phiên bản đã dùng |

Không phải mọi template đều cần cùng bộ file. Library có thể không cần deployment hoặc alert production; background worker cần hướng dẫn retry, queue depth và dead-letter queue; frontend cần phân biệt telemetry trình duyệt với telemetry server. **Phạm vi phải phù hợp loại workload**, thay vì cố sao chép một cây thư mục duy nhất sang mọi dự án.

### Ví dụ repository sau khi sinh

~~~text
orders-api/
├── .github/
│   ├── workflows/
│   │   └── ci.yml
│   └── CODEOWNERS
├── src/
│   ├── app.ts
│   └── telemetry.ts
├── test/
│   └── health.test.ts
├── docs/
│   ├── architecture.md
│   ├── configuration.md
│   └── operations.md
├── deploy/
│   ├── base/
│   └── overlays/dev/
├── observability/
│   └── dashboard.json
├── catalog-info.yaml
├── template.lock.yaml
├── README.md
├── .env.example
├── .gitignore
├── .nvmrc
├── package.json
├── package-lock.json
└── Dockerfile
~~~

`observability/dashboard.json` chỉ có ý nghĩa khi tổ chức định nghĩa được dashboard-as-code và hệ thống có cơ chế nạp/đồng bộ file đó. Nếu dashboard được cấp qua API của nền tảng, template có thể sinh **metadata/truy cập** thay cho file JSON. Không nên tạo file trang trí mà không thành phần nào sử dụng.

## 3. Luồng sinh artifact: từ input đến sản phẩm vận hành

Template nhận một bộ tham số đã được xác thực. Cùng một tập định danh đã chuẩn hóa phải được truyền cho các bước render, repository, catalog và provisioning, thay vì mỗi bước tự ghép tên.

| Thuộc tính nguồn | Ví dụ | Sử dụng |
| --- | --- | --- |
| `serviceName` | `orders-api` | Repository, artifact, `service.name`, component name |
| `displayName` | `Orders API` | Tiêu đề README và catalog |
| `ownerTeam` | `group:default/team-checkout` | Ownership catalog, chính sách repo, hỗ trợ |
| `templateVersion` | `2.1.0` | Audit, kiểm thử đầu ra, hướng dẫn nâng cấp |
| `dataClassification` | `internal` | Repo visibility, logging, truy cập, telemetry |
| `deploymentTarget` | `kubernetes` | Manifest/CD, tài liệu triển khai, đường dẫn dashboard |
| `repositoryUrl` | URL thật sau khi tạo | Liên kết README/catalog, kết quả workflow |
| `catalogRef` | Ref thật sau khi đăng ký | Kết quả self-service, backlink portal |

Các giá trị như `repositoryUrl` chỉ biết chắc chắn **sau bước tạo repository**. Nếu file cần URL, có thể render lần hai hoặc cập nhật bằng đầu ra thực tế trong bước có kiểm soát. Không công bố liên kết được tự suy đoán như thể đã tồn tại.

~~~mermaid
flowchart TD
    A[Portal / Self-service API] --> B[Xác thực tham số & quyền]
    B --> C[Resolve định danh thống nhất]
    C --> D[Render skeleton và artifact]
    D --> E[Kiểm định file & cú pháp]
    E --> F[Tạo repository và policy]
    F --> G[Thiết lập pipeline / CD]
    G --> H[Đăng ký service catalog]
    H --> I[Kết nối quan sát & links]
    I --> J[Đánh giá điều kiện READY]
    J --> K[Trả URL, owner và hướng dẫn]
~~~

Tách rõ **render** khỏi **provisioning**. Render tạo file theo template đã duyệt; provisioning tương tác với Git hosting, CI, catalog, registry và hạ tầng. Mỗi bước có trạng thái và đầu ra riêng. Khi đăng ký catalog thất bại nhưng repo đã tồn tại, hệ thống cần biết phải thử lại bước nào, không xóa hoặc tạo repo khác một cách mù quáng.

## 4. Sinh pipeline CI: bắt đầu bằng hành vi có thể kiểm chứng

Pipeline mẫu cần chứng minh repository mới là điểm khởi đầu **có thể phát triển được**. Bộ kiểm tra tối thiểu thường gồm cài dependency có khóa phiên bản, lint/format check, unit test, build và quét những rủi ro cơ bản theo policy.

**Luồng tham khảo cho HTTP service:**

| Giai đoạn | Mục đích | Điều kiện để qua |
| --- | --- | --- |
| Checkout | Lấy đúng revision đang kiểm tra | Runner chỉ có quyền đọc mã nguồn |
| Dependency install | Cài dependency tái lập từ lockfile | Không thay đổi dependency ngoài ý muốn |
| Static checks | Lint, typecheck, kiểm tra cấu hình | Không có lỗi vi phạm tiêu chuẩn |
| Tests | Unit và integration thích hợp với CI | Test xanh, kết quả có thể xem |
| Build | Tạo artifact hoặc image từ revision đã kiểm tra | Artifact được tạo thành công |
| Security checks | Dependency, secret, IaC/container scan theo chuẩn | Không vượt ngưỡng chặn đã công bố |
| Publication | Đưa artifact hợp lệ vào registry | Chỉ chạy ở ngữ cảnh được cấp quyền |
| Deployment | Triển khai đúng môi trường, theo chính sách | Có bằng chứng triển khai, rollback/health check |

**Không cấp quyền publish/deploy cho pull request chưa được tin cậy.** Các bước có credential nên ở pipeline/job riêng và chỉ chạy sau kiểm tra, phê duyệt hay bảo vệ môi trường phù hợp.

### Ví dụ GitHub Actions cho CI tối thiểu

Đoạn dưới minh họa cấu trúc workflow khi template Node.js đã sinh các script `lint`, `test`, `build`, file `.nvmrc` và `package-lock.json` tương ứng:

~~~yaml
name: Verify service
on:
  pull_request:
  push:
    branches: [main]

permissions:
  contents: read

concurrency:
  group: verify-${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true

jobs:
  verify:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - name: Checkout
        uses: actions/checkout@v4
      - name: Setup Node
        uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - name: Install dependencies
        run: npm ci
      - name: Lint
        run: npm run lint
      - name: Test
        run: npm test
      - name: Build
        run: npm run build
~~~

Ở đây `@v4` chỉ minh họa cách tham chiếu action. Khi triển khai thật, tổ chức nên **pin action bằng commit SHA đã phê duyệt** và có quy trình cập nhật SHA, cùng chính sách runner, quyền action, network và dependency. Bản sinh ra phải được kiểm thử trên chính template version đó, thay vì giả định mọi project Node đều có các script giống nhau.

Mẫu workflow trên cố ý **không có bí mật hoặc quyền ghi registry**. Một pipeline phát hành có thể dùng workflow gọi lại thành phần CI dùng chung, chỉ chạy khi có merge/tag theo chính sách, kiểm tra provenance và đăng nhập registry qua danh tính workload/OIDC ngắn hạn. Nên tham chiếu image qua **digest bất biến** ở bước triển khai, không xem tag `latest` là bằng chứng của bản build.

### Các quyết định quan trọng khi thiết kế pipeline

- **Branch protection:** yêu cầu các job kiểm định bắt buộc xanh trước khi merge; người tạo template không được lách policy bằng cách bỏ tên job.
- **Quyền tối thiểu:** `permissions: contents: read` là mặc định cho CI đọc mã; cấp quyền ghi hoặc `id-token: write` chỉ cho job thực sự cần và trong ngữ cảnh đã bảo vệ.
- **Tách trusted/untrusted:** mã từ fork hoặc pull request không được tùy ý truy cập secret, token, runner đặc quyền hay bước phát hành.
- **Dependency lock:** file lock được tạo cùng skeleton; `npm ci` phải chạy được mà không âm thầm viết lại package versions.
- **Cache:** key cache dựa trên lockfile và ngữ cảnh phù hợp; cache giúp tốc độ nhưng không được coi là nguồn đáng tin cho artifact phát hành.
- **Artifact:** ghi lại commit SHA, template version, kết quả scan, digest và môi trường phát hành; chính sách lưu giữ phù hợp dữ liệu.
- **Failure handling:** timeout, retry có giới hạn, log dễ tra cứu và nguyên nhân thất bại rõ ràng; không tự retry lệnh tạo tài nguyên thiếu idempotency.

### Khi nào nên dùng workflow dùng chung?

Nếu nhiều template cùng kiểm tra Node.js, quét bảo mật và xuất SBOM, hãy đặt logic ổn định trong **reusable workflow/component có phiên bản** do đội nền tảng duy trì. Template chỉ cần sinh lời gọi, tham số và policy phù hợp. Cách này giảm việc sửa cùng một lỗi trong hàng trăm repo.

Tuy nhiên, version của reusable workflow phải được pin hoặc kiểm soát rollout. Nếu mọi repo tự động dùng nhánh `main` của workflow chung, một lần thay đổi có thể làm hỏng đồng loạt pipeline. Cần kiểm thử tương thích, thông báo thay đổi và cơ chế rollback.

## 5. Sinh tài liệu: từ repository trống đến lần chạy đầu tiên

README được tạo sẵn là **giao diện đầu tiên của dịch vụ**. Người dùng nên clone, cài, chạy test, khởi động dev và tìm được nơi nhờ hỗ trợ mà không cần đọc nguồn template. Tài liệu không chỉ dành cho người viết mã; người trực sự cố và đội phụ thuộc cũng cần biết dịch vụ này thuộc ai.

### Bộ tài liệu tối thiểu

| File | Câu hỏi phải trả lời | Chủ thể duy trì |
| --- | --- | --- |
| `README.md` | Đây là gì, làm sao chạy/test, liên kết CI/catalog? | Đội sở hữu dịch vụ |
| `docs/configuration.md` | Cấu hình nào bắt buộc, giá trị mặc định, secret lấy qua đâu? | Đội ứng dụng + nền tảng |
| `docs/operations.md` | Health check, dashboard, logs, deploy/rollback, escalation ở đâu? | On-call/service owner |
| `docs/architecture.md` | Ranh giới dịch vụ, dependency, luồng dữ liệu chính ra sao? | Đội sở hữu dịch vụ |
| `CODEOWNERS` | Ai review thay đổi ở các đường dẫn nhạy cảm? | Nhóm được cấp quyền trên Git host |

Không nên tự sinh “kiến trúc hoàn chỉnh” cho ứng dụng chưa tồn tại. Với tài liệu kiến trúc, tạo khuôn rõ phần bắt buộc đội ứng dụng bổ sung; phân biệt dữ liệu đã biết từ template với quyết định đang chờ thiết kế.

### Ví dụ README sau render

~~~markdown
# Orders API

HTTP API cho nghiệp vụ đơn hàng.

- Owner: group:default/team-checkout
- Catalog: liên kết được cập nhật sau khi đăng ký thành công
- CI: liên kết được cập nhật sau khi tạo pipeline thành công

## Chạy cục bộ

1. Cài phiên bản Node.js được khai báo trong .nvmrc.
2. Chạy npm ci.
3. Sao chép .env.example thành .env và chỉnh thông số không nhạy cảm.
4. Chạy npm test rồi npm run dev.
5. Kiểm tra GET /healthz.

## Cấu hình

Xem docs/configuration.md. Không commit secret hoặc .env.

## Vận hành

Xem docs/operations.md để tìm dashboard, log, trace và hướng dẫn xử lý sự cố.
~~~

Đây là **mẫu minh họa trước bước cập nhật liên kết**. Khi bàn giao trạng thái `READY`, những trường mà hợp đồng yêu cầu phải có liên kết thật hoặc phải hiển thị minh bạch là “chưa được cấp”; không nên để URL ví dụ hoặc `TODO` trông như liên kết đã hoạt động. Các lệnh và endpoint trong README phải tồn tại trong repo được sinh và được kiểm thử tự động.

### Chú ý khi sinh tài liệu có biến động

**Liên kết:** repository, CI, catalog, dashboard và runbook ngoài repo nên dùng URL được trả về từ hệ thống thật; nếu chưa được cấp, cung cấp trạng thái và hướng dẫn bước tiếp theo.

**Đội sở hữu:** tên owner phải từ danh mục nhóm hợp lệ; không tự tạo địa chỉ email hay kênh chat. Khi không biết lịch trực, trỏ tới nơi tra cứu on-call được tổ chức quản lý.

**Bí mật:** `.env.example` chứa tên biến và giá trị mẫu **không nhạy cảm**. Tài liệu chỉ mô tả cách xin/quản lý secret qua nền tảng; không dán token thật vào README, YAML hay ví dụ log.

**Thao tác phá hủy:** lệnh reset database, xóa namespace hay rollback lớn phải được giải thích điều kiện và quyền, không đưa làm bước mặc định trong phần “Quick start”.

**Tính cập nhật:** phiên bản runtime, đường dẫn dashboard và lệnh triển khai cần được cập nhật qua PR khi golden path đổi; có owner chịu trách nhiệm kiểm tra link và nội dung.

### Runbook ban đầu nên có gì?

Một `docs/operations.md` đủ hữu ích có thể gồm: trạng thái health/readiness, nguồn metric/log/trace, dashboard chính, định nghĩa mức độ cảnh báo, cách xác nhận deployment mới, cách rollback đã duyệt, phụ thuộc thiết yếu và đường dẫn escalation. Các phần chưa được xác định phải đánh dấu **chưa cấu hình** theo cách có thể nhận biết; không bịa ra SLO hay lịch on-call.

## 6. Sinh và đăng ký thông tin service catalog

Service catalog cung cấp bản đồ nội bộ: dịch vụ nào đang tồn tại, ai sở hữu, thuộc hệ thống nào, dùng API/tài nguyên gì và tìm code, tài liệu, dashboard ở đâu. Template giúp mọi dịch vụ bắt đầu với metadata tối thiểu có chất lượng.

### Entity và metadata khởi tạo

Nếu nền tảng dùng Backstage-compatible catalog, template có thể sinh file sau (đã được render cho `orders-api`):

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

Đây là ví dụ **Backstage Component**, không phải schema chung của mọi service catalog. `example-org` là tổ chức Git minh họa; khi chạy thật, `github.com/project-slug` phải lấy từ repository đã tạo. Entity `group:default/team-checkout` phải thực sự tồn tại và được nền tảng xác minh quyền sở hữu.

| Trường | Ý nghĩa | Yêu cầu kiểm tra |
| --- | --- | --- |
| `metadata.name` | ID thành phần dùng tra cứu | Hợp lệ, duy nhất trong loại/namespace |
| `metadata.title` | Tên dễ đọc | Có thể khác slug mà không làm đổi ID |
| `metadata.description` | Mục đích | Không để chuỗi mơ hồ mặc định sau khi bàn giao |
| `spec.type` | Dạng thành phần | Thuộc loại catalog hỗ trợ |
| `spec.lifecycle` | Giai đoạn vận hành | Giá trị phù hợp thực tế: thử nghiệm, production, deprecated... |
| `spec.owner` | Đội chịu trách nhiệm | Tham chiếu group hợp lệ và được ủy quyền |
| `annotations` | Liên kết tích hợp | Đúng định dạng của plugin/tích hợp đang bật |

Các tham chiếu như `system`, `dependsOn`, `providesApis` và `consumesApis` có thể sinh **khi nguồn dữ liệu xác thực đã có**. Đừng đưa dependency hoặc API không tồn tại chỉ để file trông đầy đủ.

### Hai lớp trách nhiệm: file và thao tác đăng ký

Sinh `catalog-info.yaml` không đồng nghĩa dịch vụ đã xuất hiện trong portal. Cần có bước đăng ký location/entity qua cơ chế catalog, hoặc một bộ thu nhận tự động theo quy ước tổ chức, và xác minh entity đã được xử lý thành công.

~~~mermaid
sequenceDiagram
    participant P as IDP Scaffolder
    participant G as Git Provider
    participant C as Service Catalog
    P->>G: Tạo repository và ghi catalog-info.yaml
    G-->>P: repository URL thực tế
    P->>C: Đăng ký location/entity
    C-->>P: Catalog reference hoặc lỗi
    P->>C: Đọc lại entity và kiểm tra owner
    C-->>P: Entity khả dụng
~~~

Tình huống đăng ký thất bại sau khi tạo repo là lỗi **một phần**: repo vẫn tồn tại, workflow cần lưu output và cho phép retry đăng ký catalog có kiểm soát. Không gửi lại yêu cầu tạo repo chỉ vì không tìm được entity trong catalog.

### Các liên kết nên đưa vào catalog

Chỉ thêm liên kết khi có đối tượng thật và chính sách cho phép: source repo, CI, tài liệu, runbook, dashboard/log/trace, kênh hỗ trợ hoặc endpoint API. Hệ thống có thể dùng annotations, links hoặc plugin riêng; template cần tuân theo schema nền tảng đang triển khai.

Metadata catalog nên được lưu gần mã nguồn để đội sở hữu có thể cập nhật bằng pull request; những trường do chính sách trung tâm quyết định, như quyền tài nguyên hay nhãn phân loại nhạy cảm, vẫn phải được kiểm soát từ nguồn đáng tin cậy.

## 7. Sinh cấu hình quan sát mặc định

**Observability** giúp trả lời: dịch vụ có khỏe không, phản hồi chậm ở đâu, lỗi bắt đầu khi nào và yêu cầu nào gây lỗi? Template nên tạo khả năng quan sát ngay từ lần chạy đầu tiên, nhưng không gây chi phí dữ liệu quá cao hoặc ghi thông tin nhạy cảm.

Ba nguồn tín hiệu cơ bản:

| Tín hiệu | Câu hỏi | Mặc định nên có |
| --- | --- | --- |
| Metrics | Tỷ lệ lỗi, độ trễ, lưu lượng, mức bão hòa thế nào? | Request count, duration histogram, error count; runtime/resource metrics phù hợp |
| Logs | Điều gì đã xảy ra tại một thời điểm? | Log có cấu trúc với level, timestamp, service, trace correlation |
| Traces | Yêu cầu đi qua những thành phần nào? | Span inbound/outbound và trace context giữa các dịch vụ |

Hình ảnh trạng thái kết hợp tốt nhất khi cả ba loại cùng sử dụng **định danh dịch vụ, môi trường và phiên bản**.

### Quy ước danh tính telemetry

Với hệ sinh thái OpenTelemetry, template có thể thống nhất resource attributes và tham số cho exporter. Ví dụ file `.env.example` ở môi trường phát triển:

~~~dotenv
# Dùng cho local development; endpoint collector chỉ là ví dụ.
OTEL_SERVICE_NAME=orders-api
OTEL_RESOURCE_ATTRIBUTES=deployment.environment.name=local,service.version=dev
OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
OTEL_TRACES_SAMPLER=parentbased_traceidratio
OTEL_TRACES_SAMPLER_ARG=0.10
~~~

Những biến này chỉ cấu hình SDK/agent **nếu ứng dụng thực sự đã tích hợp OpenTelemetry**. Generator phải sinh instrumentation hoặc nối agent được hỗ trợ; đặt biến môi trường thôi không tự sinh ra metrics, spans hay logs. Bản địa chỉ collector local phải được đổi sang endpoint theo policy cho dev/staging/production, và phải cấu hình network/TLS/xác thực khi phù hợp.

Khi triển khai thực tế, service identity thường gồm:

- `service.name`: tên canonical ổn định (`orders-api`).
- `service.version`: phiên bản hoặc revision đang chạy; nên gắn được với artifact/deployment.
- `deployment.environment.name`: `dev`, `staging`, `production` hoặc quy ước chuẩn của tổ chức.
- Thuộc tính ownership/team do tổ chức định nghĩa: dùng đúng key và taxonomy được tài liệu hóa, không tùy tiện đổi nhãn qua từng template.

Cần phân biệt **trường do OpenTelemetry chuẩn hóa** với nhãn nội bộ riêng. Một ví dụ YAML theo DSL của tổ chức không tự động trở thành cấu hình chuẩn của OTel Collector.

### Instrumentation và correlation

Với HTTP service, template nên cung cấp instrumentation cho request inbound, HTTP/database client khi thích hợp và khả năng truyền trace context qua chuẩn được nền tảng chọn (ví dụ W3C Trace Context). Logs có cấu trúc nên chứa `trace_id` và `span_id` khi request đang nằm trong trace để có thể đi từ lỗi log sang trace.

Ví dụ log **đã được làm sạch**:

~~~json
{
  "timestamp": "2026-12-01T09:00:00Z",
  "level": "error",
  "service": "orders-api",
  "environment": "dev",
  "route": "POST /orders",
  "status_code": 503,
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "message": "Upstream request failed"
}
~~~

`trace_id` chỉ là một giá trị ví dụ. Không đưa authorization header, access token, password, request body chứa dữ liệu cá nhân hoặc thông tin thanh toán vào logs/spans. Nếu bắt buộc ghi định danh nghiệp vụ để điều tra, cần xem xét tính nhạy cảm, retention và kỹ thuật che/hàm băm được phê duyệt.

### Độ phân giải, cardinality và chi phí

- **Route template:** gắn nhãn `/orders/{id}` (hoặc dạng route chuẩn của framework) thay vì URL chứa order ID ngẫu nhiên.
- **Tránh nhãn không giới hạn:** không gắn user ID, session ID, email, request ID làm metric label vì gây cardinality cao.
- **Sampling:** có thể giảm tỷ lệ trace theo môi trường và nhu cầu; cần giữ tương quan parent/child và xét các luồng quan trọng trước khi hạ mức lấy mẫu.
- **Retention:** logs, metrics, traces có thời hạn lưu khác nhau theo loại dữ liệu, chi phí và yêu cầu tuân thủ.
- **PII và secrets:** lọc tại ứng dụng và collector nếu có, nhưng ưu tiên **không phát sinh** dữ liệu nhạy cảm ngay từ đầu.

Số liệu nên có **kích thước nhãn nhỏ và có kiểm soát**. Một metric về thời gian phản hồi thường cần môi trường, dịch vụ, phương thức, mẫu route, status group; nó hiếm khi cần từng URL thực tế.

### Dashboard và cảnh báo mặc định

Một dashboard khởi tạo cho HTTP service có thể hiển thị:

| Nhóm biểu đồ | Gợi ý chỉ số | Mục đích |
| --- | --- | --- |
| Traffic | Requests/second theo route template | Biết mức tải |
| Errors | 5xx rate và tỷ lệ 5xx | Phát hiện lỗi phía dịch vụ |
| Latency | p50/p95/p99 duration (histogram phù hợp) | Nhận diện chậm trễ |
| Saturation | CPU, memory, connection pool, queue depth nếu có | Đánh giá giới hạn tài nguyên |
| Release | Version/revision và mốc deployment | Liên hệ thay đổi với sự cố |
| Dependencies | Lỗi, timeout của downstream | Khoanh vùng nguyên nhân |

Không tự sinh SLO số học hoặc paging alert production chưa được đội sở hữu chấp nhận. Với dịch vụ thử nghiệm, template có thể tạo dashboard sẵn và cảnh báo cơ bản không paging; alert production phải được thiết kế theo độ tin cậy cần thiết, lịch trực và noise budget. Khi service lên production, các tiêu chí uptime/latency/error budget cần được phê duyệt, sau đó mới cấu hình cảnh báo burn-rate nếu phù hợp.

Dashboard có thể được tạo từ IaC/dashboard-as-code hoặc API. Link trong catalog/README phải trỏ đến dashboard đã được cấp thực tế, và quyền xem dashboard cần phù hợp với nhóm chủ sở hữu.

## 8. Gắn bốn nhóm artifact vào cùng một pipeline khởi tạo

Một workflow ổn định phải kiểm tra quan hệ giữa các file và các hệ thống sau render. Đừng coi nhiệm vụ kết thúc ở việc có đủ file trên ổ đĩa.

**Các bước đề xuất:**

1. Kiểm tra input và authorization. Resolve tên repo, component, telemetry identity và owner từ nguồn chính thức.
2. Chọn template version được duyệt. Render skeleton, CI, docs, catalog metadata và config quan sát với một `renderContext` bất biến.
3. Kiểm tra file: không còn placeholder thiếu dữ liệu, schema/YAML hợp lệ, CI tham chiếu script có thật, không chứa secret.
4. Tạo repository và áp chính sách (visibility, branch protection, quyền nhóm).
5. Kết nối CI/CD, registry, môi trường hoặc GitOps theo lựa chọn được phép.
6. Đăng ký catalog; đọc lại entity; ghi nhận catalog ref.
7. Cấp hoặc tìm dashboard/collector integration và xác minh identity đã cấu hình.
8. Điền liên kết thật vào README/catalog hoặc đánh dấu rõ bước chưa hoàn tất; tổng hợp output cho portal.

### Phân biệt mức hoàn thành

| Trạng thái | Điều kiện thực tế |
| --- | --- |
| `VALIDATED` | Input, quyền và policy hợp lệ |
| `RENDERED` | Bộ file được sinh và kiểm tra tĩnh thành công |
| `REPOSITORY_CREATED` | Repository tồn tại, mã và policy cơ bản đã áp |
| `PIPELINE_CONFIGURED` | CI được nhận diện và cấu hình đúng, chưa chắc đã chạy xanh |
| `CATALOG_REGISTERED` | Entity đã xuất hiện hợp lệ trong catalog |
| `OBSERVABILITY_CONFIGURED` | Integration/config đã cấp theo hợp đồng, chưa khẳng định có traffic |
| `READY` | Mọi điều kiện bàn giao bắt buộc của template đã đạt |
| `PARTIAL_FAILURE` | Có tài nguyên đã tạo nhưng một hoặc nhiều bước bắt buộc thất bại |

Một template có thể định nghĩa **`READY` chỉ khi first green build thành công**, hoặc định nghĩa `READY` là bộ hạ tầng đã cấu hình và theo dõi “first green build” riêng. Lựa chọn nào cũng được nếu hợp đồng công bố rõ, API trả trạng thái chính xác và không tô hồng kết quả.

### Kết quả bàn giao qua self-service API

~~~json
{
  "operationId": "op-8127",
  "status": "READY",
  "templateId": "node-http-service",
  "templateVersion": "2.1.0",
  "serviceName": "orders-api",
  "repositoryUrl": "https://github.com/example-org/orders-api",
  "catalogRef": "component:default/orders-api",
  "pipelineUrl": "https://github.com/example-org/orders-api/actions"
}
~~~

Các URL là ví dụ minh họa. Thực tế, lấy URL và ref từ API provider/công cụ catalog. Nếu một dashboard chưa được tạo và không nằm trong hợp đồng bắt buộc, đừng sinh `dashboardUrl` giả; có thể trả `observabilityStatus` kèm hành động cần làm.

## 9. Bảo mật và khả năng vận hành mặc định

Artifact khởi tạo thường được sao chép tới rất nhiều kho mã, nên cấu hình kém an toàn có thể lan rộng. Golden path phải có guardrail tương ứng với từng điểm tiêu thụ.

| Điểm kiểm soát | Mặc định khuyến nghị |
| --- | --- |
| CI permission | Chỉ quyền đọc cho verify; cấp write/OIDC ở job phát hành đã bảo vệ |
| CI dependencies | Lockfile + version/pin action được duyệt, kiểm định nguồn gốc |
| Repository | Visibility theo phân loại dữ liệu, branch protection, CODEOWNERS hợp lệ |
| Secrets | Runtime identity/secret manager; không render token vào YAML, docs, Git |
| Catalog | Owner đã xác thực, không mạo danh hoặc tham chiếu entity không có |
| Telemetry | Scrub dữ liệu nhạy cảm, kiểm soát nhãn, quyền truy cập, retention |
| Deployment | Resource limits, image bất biến, health probes, policy môi trường |
| Audit | Lưu request ID, template version, hành động/đầu ra, không ghi credential |

CI và catalog là các “điểm thực thi” khác nhau: file có branch policy đẹp không có nghĩa Git host đã áp branch protection; catalog YAML đúng schema không có nghĩa entity đã được đăng ký. Kiểm tra cả **artifact được sinh** lẫn **trạng thái thực tế ở hệ thống đích**.

Một lỗi dễ bỏ sót là **template injection**: tham số như `description` có thể chứa ký tự đặc biệt làm vỡ YAML/Markdown nếu render bằng thay chuỗi thô. Nên dùng serializer hoặc escape theo ngữ cảnh, validate đường dẫn, giới hạn đầu vào và không chuyển bất kỳ input tự do nào thành shell command. Metadata được đọc từ hệ thống bên ngoài phải được xem là dữ liệu chưa tin cậy cho đến khi xác thực.

## 10. Kiểm thử chất lượng bộ đầu ra

Chỉ kiểm thử chức năng generator “ghi file thành công” là chưa đủ. Cần chạy kiểm thử trên **repository được sinh** để bảo đảm lập trình viên có thể dùng ngay.

### Ma trận kiểm thử

| Tầng | Nội dung kiểm tra | Ví dụ kết quả lỗi |
| --- | --- | --- |
| Template schema | Input đúng loại, thiếu field bị báo rõ | `ownerTeam` sai không được lọt vào catalog |
| Render snapshot | Các file bắt buộc tồn tại, placeholder không sót | CI trỏ `app_name` chưa render |
| YAML / workflow lint | CI, catalog và manifest hợp lệ | YAML parsing thất bại |
| Build/test từ repo sinh | Install, lint, test, build xanh | Script `npm run build` không tồn tại |
| Doc validation | Lệnh trong README chạy, link bắt buộc đúng | `GET /healthz` không tồn tại |
| Catalog integration | Entity hợp lệ, owner/ref/URL khớp | Catalog không resolve `owner` |
| Observability smoke | Dịch vụ phát metrics/spans/logs khi có request | Đặt biến OTel nhưng không có instrumentation |
| Security | Secret scan, quyền CI/repo, telemetry scrub | Secret lộ trong file hoặc artifact |
| Failure/retry | Lỗi bước catalog/collector, retry an toàn | Tạo repository trùng sau timeout |

### Test theo đặc tả hành vi

~~~text
Given: node-http-service@2.1.0
And:   serviceName=orders-api
And:   ownerTeam=group:default/team-checkout
When:  template được render và chạy trong môi trường test
Then:  repository có CI, README, docs, catalog, telemetry config
And:   các script mà CI gọi tồn tại và chạy xanh
And:   service.name của telemetry là orders-api
And:   metadata catalog dùng đúng owner và repository đã tạo
And:   README hướng dẫn đúng endpoint/commands có thật
And:   không file nào chứa secret hoặc placeholder chưa render
~~~

Với integration test có tạo repo, dashboard hoặc namespace thật, nên dùng sandbox có quota và cơ chế dọn dẹp riêng. Không dùng quyền production để kiểm thử template; không tái sử dụng credential nội bộ trong snapshot. Nếu môi trường test không hỗ trợ collector, có thể dùng collector giả hoặc exporter nội bộ để xác minh có telemetry, nhưng không tuyên bố đã kiểm chứng hệ thống quan sát production.

### Tình huống lỗi một phần cần kiểm thử

- Repo đã có, catalog service bị từ chối: giữ `repositoryUrl`, trả lỗi có thể retry bước catalog.
- Repo và CI thành công nhưng dashboard provisioning timeout: đánh dấu đúng trạng thái và thử lại bằng `operationId`, không sinh dashboard trùng.
- Workflow YAML đúng nhưng không tìm thấy `npm run lint`: test của template phải phát hiện trước khi công bố.
- Owner group bị xóa sau lúc nhập form: kiểm tra lại khi đăng ký catalog và báo lỗi rõ.
- Pipeline có quyền `write` trên untrusted PR: kiểm tra policy phải chặn phát hành template.
- Thay đổi tên dịch vụ khi đã cấp phát một phần: không âm thầm đổi tên các resource đã tạo; cần operation/migration rõ ràng.

## 11. Phiên bản hóa và nâng cấp sau khi tạo repository

Project template là sản phẩm nội bộ có phiên bản, nhưng bản sao mã được sinh ra trở thành repository do đội ứng dụng vận hành. Một bản cập nhật template **không tự động sửa** mọi repository cũ. Cần tách hai loại thay đổi:

- **Template release:** cập nhật skeleton, CI, docs, metadata catalog hoặc cấu hình telemetry cho dịch vụ tạo mới.
- **Fleet update:** cập nhật các repo đã tồn tại qua reusable workflow, module dùng chung, pull request tự động hoặc migration có review.

Ví dụ, khi nền tảng đổi quy ước `service.name` hoặc chuyển sang exporter OTLP mới, sửa template mới thôi chưa đủ cho những repo đang chạy. Đội nền tảng cần biết repo nào được tạo từ template/version nào để xây dựng kế hoạch cập nhật phù hợp.

Có thể sinh metadata nhỏ:

~~~yaml
# template.lock.yaml
template:
  id: node-http-service
  version: 2.1.0
  generatedBy: internal-developer-platform
~~~

File này không nên chứa input nhạy cảm. Ghi nhận thêm thông tin môi trường chỉ khi policy cho phép và có nhu cầu vận hành thực tế.

### Chế độ bảo trì nên công bố

| Thành phần | Cách cập nhật |
| --- | --- |
| CI workflow | Reusable workflow versioned hoặc PR cập nhật file được sinh |
| Runtime/dependencies | PR theo lịch, lockfile và kiểm tra tương thích |
| Docs/runbook | Owner cập nhật sát thay đổi ứng dụng; nền tảng cung cấp mẫu mới |
| Catalog metadata | Owner sửa qua Git; nền tảng kiểm tra policy và đồng bộ |
| Telemetry conventions | Bộ chuẩn chung có version, migration theo dịch vụ |
| Dashboard/alert | Dashboard-as-code hoặc platform-managed, có ownership rõ |

Khi thay đổi lớn như quy tắc naming, quyền CI hoặc định dạng catalog, cần có changelog, compatibility test, kế hoạch deprecation và đường dẫn rollback. Số lượng PR nâng cấp thành công, số repo còn lệch chuẩn và ticket hỗ trợ là những chỉ số hữu ích để theo dõi sức khỏe sản phẩm nền tảng.

## 12. Thực hành: bàn giao dịch vụ `orders-api` có khả năng vận hành

**Yêu cầu:** một developer của nhóm Checkout tạo `orders-api` bằng mẫu HTTP service, repository private, có pipeline kiểm định, tài liệu khởi động, catalog và quan sát mặc định ở môi trường dev.

**Bước 1 — Xác nhận contract.** Generator có template version, slug, owner, dữ liệu và đích triển khai hợp lệ; policy tính ra repo organization, namespace và quyền truy cập. Không lấy tên nhóm từ chuỗi người dùng nhập tự do nếu chưa được identity/catalog xác thực.

**Bước 2 — Render bộ khung.** Từ cùng một định danh, tạo `package.json`, lockfile, source/health test, `ci.yml`, README/docs, `catalog-info.yaml`, cấu hình instrumentation và metadata template. Các file nhất quán về tên dịch vụ, owner và môi trường.

**Bước 3 — Kiểm tra bộ file.** Parse YAML, xác minh không có placeholder hoặc secret, chạy lint/test/build trên repository tạm. Kiểm tra dashboard manifest hoặc config telemetry với bộ schema thực tế của nền tảng.

**Bước 4 — Cấp phát.** Tạo repo và branch protection, cấu hình pipeline, đăng ký catalog và kết nối dashboard. Mỗi bước ghi output thực tế và trạng thái. Có lỗi thì workflow hỗ trợ retry theo idempotency key và tài nguyên đã tồn tại.

**Bước 5 — Bàn giao.** Developer nhận repository URL, CI URL, catalog ref, README và nơi xem log/metrics/traces khi đã được cấp. Họ chạy `npm ci`, `npm test`, `npm run dev`, gọi `GET /healthz` và xác nhận CI xanh. Nếu hợp đồng yêu cầu dashboard, truy cập dashboard để kiểm tra có telemetry sau một request thử.

### Checklist trước khi phát hành project template

- [ ] Pipeline mẫu trỏ tới scripts/runtime/lockfile thực sự có trong repository được sinh.
- [ ] CI có quyền tối thiểu; bước publish/deploy được bảo vệ và có quản lý credential riêng.
- [ ] README và runbook có lệnh đúng, owner đúng, liên kết thật hoặc trạng thái chưa cấp rõ ràng.
- [ ] Catalog entity dùng canonical slug, owner hợp lệ và đã được đăng ký/xác minh.
- [ ] Cấu hình telemetry có `service.name`, môi trường, version; instrumentation và exporter được kết nối.
- [ ] Logs/traces/metrics tránh secret, PII và nhãn cardinality không giới hạn.
- [ ] Dashboard/alert có nơi sở hữu, cơ chế cấp phát và điều kiện sử dụng đã công bố.
- [ ] Có kiểm thử render, chạy thử repo sinh, kiểm thử policy và lỗi một phần.
- [ ] Template version được ghi nhận; có phương án nâng cấp CI, catalog và telemetry cho repo cũ.

**Dấu hiệu một template tốt** là lập trình viên có thể chuyển từ yêu cầu tạo dịch vụ sang commit đầu tiên, build xanh và tìm thấy dịch vụ trong catalog mà không phải truy tìm tài liệu hay sửa các mảnh cấu hình rời rạc. Đối với IDP, pipeline, tài liệu, catalog và quan sát là các phần liên kết của cùng một trải nghiệm sản phẩm: sinh ra nhất quán, kiểm thử được và có người chịu trách nhiệm vận hành.
