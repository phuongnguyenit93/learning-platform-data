# Thiết kế template tạo kho mã, cấu trúc ứng dụng và cấu hình ban đầu

## 1. Bài toán và vai trò trong Internal Developer Platform

Trong một **Internal Developer Platform (IDP)**, lập trình viên không nên phải tự tìm tài liệu rời rạc, sao chép kho mã cũ, xin từng quyền rồi tự ghép pipeline mỗi khi bắt đầu dịch vụ mới. Một **project template** định nghĩa cách khởi tạo một loại dự án đã được tổ chức phê duyệt: nó tạo kho mã, bố trí mã nguồn và kiểm thử, đặt cấu hình mặc định, nối các công cụ vận hành và bàn giao một điểm bắt đầu có thể chạy được.

Template là một phần của **golden path** (lộ trình chuẩn) nhưng không phải toàn bộ golden path. Golden path còn gồm quyền truy cập, hạ tầng, triển khai, quan sát, tài liệu và hỗ trợ. Một template tốt giúp lập trình viên tự phục vụ những công việc lặp lại, trong khi đội nền tảng bảo đảm các mặc định về bảo mật, khả năng vận hành và chi phí.

Ví dụ, khi đội Checkout cần tạo `orders-api`, họ chọn mẫu **HTTP Service**, điền tên dịch vụ và đội sở hữu. Nền tảng tạo một repository riêng với ứng dụng khởi động được, kiểm thử, CI, cấu hình triển khai môi trường phát triển, tài liệu và khai báo service catalog. Người tạo có thể chạy thử và mở pull request đầu tiên mà không phải tự thiết kế lại bộ khung.

**Mục tiêu của bài học:** thiết kế một template có hợp đồng đầu vào/đầu ra rõ ràng; tách nguồn template khỏi repository được sinh; chọn cấu trúc ứng dụng và cấu hình an toàn; nối vòng đời self-service với catalog, CI/CD và hạ tầng; kiểm thử, phiên bản hóa và đo chất lượng template.

### Những loại template thường gặp

| Loại | Đầu ra điển hình | Điểm cần chuẩn hóa |
| --- | --- | --- |
| HTTP API/service | Ứng dụng có health endpoint, test, container, deployment | Cấu hình HTTP, quyền mạng, health/readiness, quan sát |
| Background worker | Tiến trình xử lý hàng đợi hoặc lịch | Retry, idempotency, dead-letter queue, shutdown |
| Frontend | Ứng dụng web, test, build, cấu hình hosting | Biến môi trường client, CSP, kiểm tra dependency |
| Library/SDK | Gói thư viện và pipeline phát hành | Phiên bản, tương thích, metadata package, provenance |
| Infrastructure module | Module khai báo tài nguyên và pipeline kiểm định | Policy, giới hạn quyền, kiểm soát drift, ownership |

Không nên dùng một template “siêu tổng quát” với hàng chục lựa chọn khiến kết quả khó kiểm soát. Hãy bắt đầu từ vài loại dịch vụ có nhu cầu rõ ràng, dùng thành phần chung cho CI, quan sát và policy, rồi chỉ thêm biến thể khi chúng tạo ra khác biệt thực sự.

## 2. Thiết kế từ hành trình của lập trình viên

Trước khi viết file mẫu, hãy mô tả trải nghiệm tạo dự án như một **hợp đồng dịch vụ nội bộ**:

1. **Khám phá:** người dùng tìm template qua portal/catalog và đọc mục đích, điều kiện sử dụng, ví dụ đầu ra.
2. **Khai báo:** nhập tên dịch vụ, đội sở hữu, loại workload, độ nhạy dữ liệu và các tùy chọn được phép.
3. **Kiểm tra:** nền tảng xác thực người dùng, quyền đội nhóm, tên trùng, quota, policy và sự phù hợp của template.
4. **Khởi tạo:** tạo mã nguồn, repository, quyền truy cập, CI và đăng ký catalog theo thứ tự có kiểm soát.
5. **Bàn giao:** trả URL repository, entity catalog, CI và hướng dẫn chạy/triển khai.
6. **Theo dõi:** báo trạng thái từng bước, lỗi có thể xử lý và khả năng thử lại an toàn.

~~~mermaid
flowchart LR
    A[Developer Portal] --> B[Chọn template]
    B --> C[Nhập tham số]
    C --> D{Xác thực & policy}
    D -->|Không đạt| E[Thông báo lỗi cụ thể]
    D -->|Đạt| F[Render bộ khung]
    F --> G[Tạo repository]
    G --> H[Thiết lập CI và quyền]
    H --> I[Đăng ký service catalog]
    I --> J[Trả liên kết & hướng dẫn]
~~~

Một kết quả **READY** phải có ý nghĩa cụ thể. Chẳng hạn, “đã tạo repo” chỉ là `REPOSITORY_CREATED`; chỉ dùng `READY` khi các bước bắt buộc theo hợp đồng đều thành công. Nếu việc cấp tài nguyên hoặc triển khai là tùy chọn, cần biểu diễn riêng trạng thái đó.

### Xác định hợp đồng đầu vào và đầu ra

| Nhóm | Ví dụ | Quy tắc |
| --- | --- | --- |
| Nhận dạng | `serviceName = orders-api` | Duy nhất trong phạm vi tổ chức, chuẩn hóa thành một định danh ổn định |
| Sở hữu | `ownerTeam = team-checkout` | Chọn từ identity/service catalog, người yêu cầu có quyền tạo cho đội |
| Loại dự án | `templateId = node-http-service` | Template có phiên bản rõ ràng và được hỗ trợ |
| Mức dữ liệu | `dataClassification = internal` | Quyết định cấu hình logging, lưu trữ, truy cập phù hợp |
| Đích triển khai | `deploymentTarget = kubernetes` | Chỉ hiển thị đích mà đội/ngữ cảnh được phép dùng |
| Đầu ra | `repositoryUrl`, `catalogRef`, `pipelineUrl` | URL thực tế, có thể truy cập sau khi bước tương ứng hoàn tất |

Phân biệt rõ **tham số khởi tạo** (tên, owner, lựa chọn kiến trúc) với **cấu hình runtime** (endpoint, feature flag, tài nguyên) và **bí mật** (token, mật khẩu, khóa). Không được đưa bí mật vào tham số template rồi render thành file commit lên Git.

## 3. Chọn ranh giới trách nhiệm của template

Template nên sở hữu các quyết định lặp lại ở thời điểm tạo dự án, không âm thầm biến thành công cụ quản trị toàn bộ vòng đời dịch vụ.

| Thành phần | Template nên làm gì? | Ai duy trì sau khi tạo? |
| --- | --- | --- |
| Repository | Tạo tên, nhánh mặc định, bảo vệ nhánh, nhóm quyền theo policy | Đội sở hữu repo và quản trị mã nguồn |
| Bộ khung ứng dụng | Sinh entry point, health endpoint, test và cấu trúc module | Đội sản phẩm |
| CI | Bật lint, test, build, kiểm tra phụ thuộc và artifact | Đội sản phẩm với workflow chuẩn của nền tảng |
| CD | Kết nối lộ trình triển khai được hỗ trợ, chỉ rõ điều kiện phê duyệt | Đội ứng dụng và đội nền tảng |
| Hạ tầng | Gọi API/module tự phục vụ có policy, quota và audit | Nền tảng quản lý tài nguyên; đội dùng chịu trách nhiệm workload |
| Catalog | Đăng ký thành phần, owner, loại dịch vụ và liên kết | Owner cập nhật metadata theo vòng đời |
| Cấu hình | Tạo giá trị mặc định không nhạy cảm và schema cấu hình | Owner điều chỉnh qua GitOps/config service |
| Bí mật | Tạo tham chiếu tới secret manager hoặc hướng dẫn yêu cầu quyền | Nền tảng quản lý cơ chế; owner quản lý phạm vi sử dụng |

Ba nguyên tắc thiết kế quan trọng:

- **Mặc định đủ an toàn:** cấu hình hợp lệ có sẵn; không bật quyền công khai, đặc quyền hệ thống hay endpoint quản trị chỉ vì dễ thử nghiệm.
- **Ít lựa chọn nhưng đủ mở rộng:** với mỗi tham số mới, xác định trường hợp sử dụng, ràng buộc và cách kiểm thử; tùy chọn không được biến thành ma trận khó bảo trì.
- **Bàn giao rõ quyền sở hữu:** sau khi sinh repo, đội sản phẩm có thể thay đổi mã nguồn; đội nền tảng chịu trách nhiệm chất lượng template và các thành phần dùng chung.

Một quyết định thiết kế hữu ích là tách template lõi (`service-http`) khỏi các **module dùng chung** như CI workflow, cấu hình telemetry, manifest triển khai. Cách này tránh nhân bản cùng một chính sách qua nhiều bộ khung.

## 4. Cấu trúc nguồn template và repository được sinh

Cần phân biệt hai kho mã:

- **Kho template:** do đội nền tảng sở hữu, chứa bộ khung, mô tả input, bước sinh và kiểm thử template.
- **Kho ứng dụng được sinh:** do đội sản phẩm sở hữu, chứa mã chạy thật, cấu hình, tài liệu và lịch sử thay đổi riêng.

Ví dụ cấu trúc **nguồn template**:

~~~text
templates/
└── node-http-service/
    ├── template.yaml                 # Metadata, tham số, đầu ra, phiên bản
    ├── skeleton/
    │   ├── README.md
    │   ├── catalog-info.yaml
    │   ├── package.json
    │   ├── src/
    │   │   ├── app.ts
    │   │   └── config.ts
    │   ├── test/
    │   │   └── health.test.ts
    │   ├── Dockerfile
    │   ├── .gitignore
    │   ├── .editorconfig
    │   ├── .github/
    │   │   └── workflows/ci.yml
    │   ├── config/
    │   │   └── default.yaml
    │   └── deploy/
    │       ├── base/
    │       └── overlays/dev/
    └── tests/
        ├── valid-input.json
        └── expected-files.txt
~~~

Sau khi render với `serviceName=orders-api`, người dùng nhận được **repository `orders-api`**, mang nội dung từ `skeleton/`, không mang các file quản trị template như `template.yaml` hay `tests/expected-files.txt`.

Một cấu trúc ứng dụng nên trả lời được ngay năm câu hỏi: chạy ở đâu (`src/`), kiểm thử thế nào (`test/`), build ra sao (`Dockerfile` và CI), triển khai thế nào (`deploy/`), ai sở hữu và liên hệ ở đâu (`catalog-info.yaml`, `README.md`). Không tạo hàng chục thư mục “phòng khi cần” làm rối dịch vụ mới.

### Phân tách cấu hình theo mục đích

| Vị trí | Nội dung hợp lệ | Không được chứa |
| --- | --- | --- |
| `config/default.yaml` | Port, timeout mặc định, cấu hình telemetry không nhạy cảm | Token, password, private key |
| `deploy/base/` | Deployment, probe, resource request/limit chuẩn | Credential môi trường thật |
| `deploy/overlays/dev/` | Khác biệt đã được kiểm soát cho môi trường dev | Bản sao cấu hình production không cần thiết |
| CI workflow | Các bước build/test và tham chiếu secret được cấp ở runtime | Secret dạng chuỗi hard-code |
| `README.md` | Runbook khởi động, cách test, đường dẫn hỗ trợ | Bí mật thực hoặc thông tin nội bộ vượt phạm vi chia sẻ repo |

Cấu hình nên được định kiểu và kiểm tra lúc khởi động. Ví dụ port phải là số hợp lệ, timeout phải dương, endpoint bắt buộc phải có; khi sai nên báo lỗi rõ ràng và dừng sớm.

## 5. Định nghĩa template như một hợp đồng có phiên bản

Dưới đây là **đặc tả minh họa trung lập với công cụ**, nhằm diễn đạt hợp đồng của một project template. Các trường `actions` và `outputs` phải được ánh xạ sang API/scaffolder cụ thể của IDP; đoạn này không phải schema sẵn có của Backstage hay bất kỳ sản phẩm nào.

~~~yaml
apiVersion: idp.example/v1
kind: ProjectTemplate
metadata:
  id: node-http-service
  title: Node.js HTTP Service
  version: 1.2.0
  owner: platform-team
  description: Khởi tạo HTTP API với CI, catalog và triển khai dev
spec:
  inputs:
    serviceName:
      type: string
      required: true
      pattern: '^[a-z][a-z0-9-]{2,39}$'
      example: orders-api
    ownerTeam:
      type: catalogGroup
      required: true
    dataClassification:
      type: enum
      values: [public, internal, confidential]
      default: internal
    visibility:
      type: enum
      values: [private, internal]
      default: private
  actions:
    - validateRequest
    - renderSkeleton
    - createRepository
    - applyRepositoryPolicy
    - configurePipeline
    - registerServiceCatalog
  outputs:
    - repositoryUrl
    - catalogRef
    - pipelineUrl
~~~

Ví dụ mẫu quy định tên dịch vụ bắt đầu bằng chữ thường, dài 3–40 ký tự, chứa chữ thường, số hoặc dấu gạch nối. Regex trên vẫn cho phép tên kết thúc bằng dấu gạch nối; nếu hệ sinh thái đích không chấp nhận, cần thêm kiểm tra kết thúc bằng chữ/số. Đừng chỉ dựa vào validation trên giao diện: API backend phải kiểm tra lại và giải quyết tình huống hai yêu cầu đồng thời muốn lấy cùng một tên.

Nên phân biệt ba kiểu giá trị:

- **Nhập trực tiếp:** mô tả ngắn hoặc tên dịch vụ, có độ dài tối đa và kiểm tra ký tự.
- **Chọn từ nguồn dữ liệu chuẩn:** đội sở hữu từ identity/catalog; cluster hoặc account từ danh sách tài nguyên đã cấp phép.
- **Suy ra từ policy:** namespace, registry, nhánh chính, mức log mặc định hoặc nhãn ownership. Các giá trị này không nên mở cho người dùng sửa tùy tiện.

Một template có phiên bản phải ghi nhận phiên bản đã dùng trong metadata không nhạy cảm của repo được sinh, ví dụ `template.lock.yaml`. Điều đó giúp điều tra lỗi và đề xuất nâng cấp mà không vô tình rò rỉ tham số bí mật.

~~~yaml
# template.lock.yaml - trong repository được tạo
template:
  id: node-http-service
  version: 1.2.0
  source: internal-developer-platform
~~~

## 6. Cách render mã nguồn và cấu hình ban đầu

Generator phải áp dụng quy tắc thay thế **có kiểm soát**, hiểu loại dữ liệu và đường dẫn. Không dùng phép thay toàn cục vô điều kiện trên mọi file: tên dịch vụ xuất hiện trong URL, tên package, nhãn Kubernetes và tên hiển thị có thể cần các quy tắc khác nhau.

Ví dụ với input:

~~~json
{
  "templateId": "node-http-service",
  "templateVersion": "1.2.0",
  "serviceName": "orders-api",
  "ownerTeam": "team-checkout",
  "dataClassification": "internal",
  "visibility": "private"
}
~~~

Các giá trị có thể được dẫn xuất như sau:

| Giá trị | Kết quả | Nơi sử dụng |
| --- | --- | --- |
| `serviceName` | `orders-api` | Tên repo, label ứng dụng, component name |
| `ownerTeam` | `team-checkout` | Catalog owner và quyền repository |
| `packageName` | `@internal/orders-api` | Tên package theo quy tắc tổ chức |
| `containerName` | `orders-api` | Tên container và metadata triển khai |
| `namespace` | Do policy/cấp phát hạ tầng quyết định | Không suy đoán chỉ từ tên đội |

**Dùng một mẫu duy nhất làm nguồn cho cùng một giá trị**, tránh việc người dùng điền tên ứng dụng ở ba nơi dẫn đến lệch catalog, CI và deployment.

### Ví dụ file catalog được sinh

Nếu nền tảng sử dụng catalog tương thích Backstage, file `catalog-info.yaml` có thể có dạng:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: orders-api
  description: HTTP API cho nghiệp vụ đơn hàng
  annotations:
    github.com/project-slug: example-org/orders-api
spec:
  type: service
  lifecycle: experimental
  owner: group:default/team-checkout
~~~

`example-org` là tên tổ chức minh họa. Trong hệ thống thật, slug repository và entity owner phải được lấy từ kết quả cấp phát và identity/catalog; không tự tạo owner chưa tồn tại. Nếu catalog dùng chuẩn khác, ánh xạ cùng các trường ý nghĩa thay vì sao chép nguyên schema.

### Ví dụ CI nền tảng khởi tạo

Với GitHub Actions, workflow tối thiểu có thể chạy install, test và build trên pull request:

~~~yaml
name: ci
on:
  pull_request:
  push:
    branches: [main]
permissions:
  contents: read
jobs:
  verify:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version-file: .nvmrc
          cache: npm
      - run: npm ci
      - run: npm test
      - run: npm run build
~~~

Đây là ví dụ để hiểu cấu trúc, cần thay phiên bản Action bằng **commit SHA đã được tổ chức phê duyệt** khi sử dụng thực tế. Template cũng cần tạo `package-lock.json` hợp lệ, cấu hình `.nvmrc` theo phiên bản runtime đang được hỗ trợ và bảo đảm các script `test`, `build` tồn tại. Pipeline thực tế nên bổ sung lint, quét dependency, quét secret, SBOM, chính sách artifact và quyền phát hành tối thiểu theo tiêu chuẩn tổ chức.

Với triển khai, template chỉ nên tạo manifest/deployment config được thừa nhận bởi nền tảng. Chẳng hạn cấu hình Kubernetes cần có readiness/liveness probe phù hợp, resource request/limit, security context và nhãn owner. Pipeline triển khai lấy image theo digest không đổi; credential để đẩy hoặc triển khai phải lấy thông qua danh tính workload/OIDC hoặc secret manager ở runtime.

### README làm điểm khởi hành

README được tạo nên trả lời được:

1. Dịch vụ này làm gì và ai sở hữu?
2. Điều kiện chạy cục bộ và lệnh install/test/start là gì?
3. Cấu hình nào cần đặt qua biến môi trường; cách xin secret trong môi trường dev?
4. CI chạy khi nào, kết quả xem ở đâu, deploy dev ra sao?
5. Dashboard, logs, traces, runbook và kênh hỗ trợ ở đâu?
6. Nơi cập nhật thông tin trong catalog và chính sách thay đổi template là gì?

Không nên để README chứa liên kết giả hoặc `TODO` không được giải thích. Nếu một tài nguyên chưa được cấp, hiển thị trạng thái **chưa tạo** và hướng dẫn đúng bước tiếp theo.

## 7. Điều phối quá trình tự phục vụ và xử lý lỗi

Khi người dùng bấm “Create service”, một **scaffolding workflow** có nhiều hiệu ứng bên ngoài diễn ra. Mỗi bước cần lưu trạng thái, đầu ra và thông tin audit để có thể khôi phục khi lỗi.

| Bước | Kiểm tra trước khi chạy | Điều kiện thành công |
| --- | --- | --- |
| 1. Authorization | Người yêu cầu thuộc hoặc được ủy quyền bởi owner team | Quyền đã xác nhận |
| 2. Validation | Schema, policy, tên trùng, quota, template version | Yêu cầu hợp lệ |
| 3. Render | Nội dung template đáng tin cậy, biến đã được chuẩn hóa | Cây file không có biến chưa render |
| 4. Create repo | Scope tổ chức, quyền và tính duy nhất của tên | Repo tồn tại, có mã ban đầu |
| 5. Configure repo/CI | Policy branch, CI identity, webhook theo allowlist | Bảo vệ nhánh và pipeline hợp lệ |
| 6. Register catalog | Metadata đúng owner/type/repo URL | Entity có thể tra cứu |
| 7. Handoff | Các bước bắt buộc đã đạt | Người dùng nhận đúng liên kết và trạng thái |

Ví dụ response của API khi tác vụ hoàn thành:

~~~json
{
  "requestId": "req-2026-00124",
  "status": "READY",
  "templateId": "node-http-service",
  "templateVersion": "1.2.0",
  "repositoryUrl": "https://github.com/example-org/orders-api",
  "catalogRef": "component:default/orders-api",
  "pipelineUrl": "https://github.com/example-org/orders-api/actions"
}
~~~

Các URL chỉ là ví dụ. Hệ thống thật phải đọc đầu ra thực tế từ bước tạo kho/đăng ký catalog, không dựng URL rồi giả định thành công.

**Idempotency** rất quan trọng. Nếu người dùng reload, bấm tạo hai lần, hoặc backend retry sau timeout, nền tảng không được sinh hai repo. API có thể nhận `idempotencyKey`, khóa yêu cầu theo người dùng + template + tên dịch vụ, lưu các bước đã thành công và trả kết quả cũ khi retry cùng yêu cầu. Nếu tên đã thuộc về một yêu cầu khác, phải báo conflict có thể hiểu được.

Với lỗi một phần, ví dụ repo đã tạo nhưng catalog đăng ký thất bại, trạng thái nên là `PARTIAL_FAILURE` cùng đường dẫn repo và hành động sửa. Có thể retry riêng bước catalog. Không nên tự xóa repository có dữ liệu của người dùng chỉ để “rollback cho sạch”; mọi hành động bù trừ cần kiểm tra tài nguyên mới tạo, chủ sở hữu và tác động. Log/audit lưu request ID, template version, các hành động và mã lỗi, nhưng che hoặc loại bỏ giá trị nhạy cảm.

## 8. Chính sách bảo vệ và bảo mật từ thời điểm tạo repo

Template tạo ra hàng loạt dịch vụ nên một sai lầm nhỏ có thể lan sang rất nhiều repo. Thiết kế policy ngay ở điểm khởi tạo giúp giảm rủi ro và khối lượng hỗ trợ sau này.

**Danh tính và quyền:** người dùng xác thực qua SSO; owner team được xác minh với nguồn đáng tin cậy. Token của generator có phạm vi tối thiểu, thời hạn ngắn, không được lưu vào repo. Mặc định repo private hoặc theo chính sách dữ liệu, cần xét quyền truy cập tổ chức trước khi chuyển sang public.

**Supply chain:** phiên bản công cụ và dependency phải có cơ chế pin/lock. CI kiểm tra mã, dependency, secret và artifact; quá trình build phát hành metadata nguồn gốc hoặc SBOM khi tổ chức yêu cầu. Template chỉ lấy mã từ nguồn được phê duyệt, không cho phép đầu vào tùy ý làm đổi đường dẫn template hoặc chèn lệnh shell.

**Ứng dụng và workload:** mã khởi tạo có health/readiness, timeout phù hợp, shutdown an toàn, tài nguyên được giới hạn, cấu hình logging không vô tình ghi PII hoặc token. Cấu hình production không được tự động mở ra internet hoặc xin quyền cluster-wide.

**Governance:** dịch vụ phải có owner, metadata vòng đời, nhãn chi phí và đường dẫn sự cố; hành động tạo hạ tầng có quota và audit. Bản ghi audit nên giữ `who/what/when/templateVersion/result` và ID liên kết với yêu cầu, không lưu credential.

Một số kiểm tra nên chạy ở cả **trước khi render**, **trước khi tạo tài nguyên** và **trong CI của repo mới**. Validation đầu vào ngăn yêu cầu sai; policy runtime bảo vệ tài nguyên; CI phát hiện drift khi mã thay đổi.

## 9. Kiểm thử template như kiểm thử một sản phẩm

Không đủ để kiểm tra “generator chạy không lỗi”. Bài kiểm thử phải xác nhận **sản phẩm được sinh thực sự hữu dụng**.

| Tầng kiểm thử | Ví dụ cần chứng minh |
| --- | --- |
| Schema/unit | Tên hợp lệ được nhận; tên trùng, owner không hợp lệ, đường dẫn độc hại bị từ chối |
| Render/golden | Render với input chuẩn sinh đúng file, không còn placeholder chưa thay và không lộ secret |
| Build/test | Repository được tạo có thể cài dependency, lint, test và build thành công |
| Runtime smoke | Ứng dụng khởi động cục bộ; health endpoint phản hồi đúng |
| Security/policy | Repo private, branch protection, quyền CI, quét secret và dependency đúng chuẩn |
| Integration | Repo, catalog, pipeline và liên kết đầu ra tương ứng cùng một service |
| Failure/retry | Timeout, tên trùng, API bên ngoài lỗi và retry không tạo tài nguyên lặp |

Dùng **golden test** để so cấu trúc, nội dung ổn định và kết quả render với dữ liệu giả. Tránh so cứng các trường thay đổi theo thời gian như request ID hay timestamp. Với kiểm thử end-to-end có tạo repo/hạ tầng, dùng sandbox tổ chức riêng, quota và cơ chế dọn dẹp có kiểm soát.

Một tình huống test hữu ích:

~~~text
Given: template node-http-service@1.2.0
And:   serviceName = orders-api, ownerTeam = team-checkout
When:  yêu cầu tạo dự án thành công
Then:  repo orders-api có package.json, source, tests, Dockerfile
And:   test/build của repo chạy thành công
And:   catalog component:default/orders-api có owner team-checkout
And:   CI được kích hoạt với quyền tối thiểu
And:   API trả đúng repositoryUrl và catalogRef
~~~

Kiểm thử lỗi cũng phải có: tạo cùng tên hai lần, request có owner không được cấp quyền, mất kết nối sau khi tạo repo, template thiếu file, giá trị chứa chuỗi nguy hiểm, quota hết. Điều này trực tiếp quyết định trải nghiệm self-service đáng tin cậy hay không.

## 10. Phiên bản, nâng cấp và tránh lệch chuẩn

Template là **sản phẩm nội bộ có vòng đời**, không phải bộ file tạo một lần rồi bỏ quên.

- **Version có nghĩa:** thay đổi nhỏ tương thích có thể tăng minor/patch; đổi cấu trúc hoặc hợp đồng đầu vào/đầu ra không tương thích cần đánh dấu breaking change và hướng dẫn di chuyển.
- **Phê duyệt:** thay đổi template qua pull request, review của đội nền tảng và chủ chuẩn công nghệ liên quan; chạy bộ kiểm thử render/build/policy trước khi phát hành.
- **Catalog template:** mô tả đối tượng sử dụng, owner, phiên bản được hỗ trợ, changelog, ví dụ đầu ra, trạng thái `active`, `deprecated` hoặc `retired`.
- **Lộ trình nâng cấp repo đã sinh:** template mới không tự sửa các repo cũ. Có thể phát PR cập nhật CI/module dùng chung, dùng công cụ cập nhật dependency hoặc hướng dẫn migration có kiểm soát.
- **Ngừng hỗ trợ:** công bố thời hạn, mẫu thay thế và cách xử lý repository cũ; không xóa template đang được tham chiếu khi người dùng còn phụ thuộc.

Cần nhận ra hai loại drift: **template drift** (các mẫu dùng lại cùng logic nhưng phiên bản cấu hình khác nhau) và **instance drift** (repo đã sinh thay đổi khác template). Giảm drift bằng reusable workflow/module, test compliance định kỳ và PR nâng cấp. Đừng cưỡng ép ghi đè mã ứng dụng của đội sản phẩm chỉ để làm giống skeleton mới.

## 11. Đo trải nghiệm nhà phát triển

IDP cần đánh giá template qua kết quả của lập trình viên, không chỉ số lượng repository được tạo.

| Chỉ số | Cách đo | Điều cần diễn giải |
| --- | --- | --- |
| Tỷ lệ tạo thành công | Số yêu cầu `READY` / số yêu cầu hợp lệ | Theo template version và nguyên nhân thất bại |
| Thời gian đến repository | Từ yêu cầu hợp lệ đến repo có thể truy cập | Độ trễ workflow, API bên ngoài |
| Time to first green build | Từ repo được tạo đến CI xanh đầu tiên | Độ dùng được của skeleton, dependency |
| Time to first dev deployment | Từ yêu cầu đến bản dev chạy được | Chất lượng kết nối golden path, cấp hạ tầng |
| Tỷ lệ phải sửa thủ công | Số repo phải chỉnh lỗi bộ khung trước build đầu tiên | Nợ kỹ thuật của template |
| Adoption và retention | Số đội dùng lại template; tỷ lệ tiếp tục dùng sau lần đầu | Sự phù hợp với nhu cầu thật |
| Ticket/support | Số ticket theo 100 lần tạo và các chủ đề thường gặp | Điểm gây cản trở trong hành trình |

Ghi telemetry theo template/version và trạng thái từng bước; bảo vệ dữ liệu người dùng và thông tin nội bộ. Kết hợp chỉ số với phỏng vấn ngắn sau lần đầu sử dụng: họ có tìm đúng mẫu, hiểu các tùy chọn, chạy được nhanh, hay phải sửa quá nhiều? Ví dụ nếu “repo tạo thành công 99%” nhưng “first green build” thấp, vấn đề nằm ở chất lượng skeleton/CI hơn là API tạo repo.

## 12. Ví dụ thiết kế hoàn chỉnh: từ yêu cầu đến dịch vụ `orders-api`

**Bối cảnh:** đội Checkout muốn có HTTP API mới, chạy trên nền tảng container tiêu chuẩn, mã nguồn riêng tư và đăng ký trong service catalog.

**Quyết định đầu vào:** người tạo chọn `node-http-service@1.2.0`, điền `orders-api`, owner `team-checkout`, phân loại dữ liệu `internal`. Nền tảng xác thực quyền trong đội, kiểm tra tên trùng và quota. Người dùng không phải chọn registry, namespace hay cấu trúc workflow; các giá trị đó do policy quyết định.

**Kết quả tạo:** repository có ứng dụng HTTP với health endpoint, test, Dockerfile, CI, cấu hình dev, README và `catalog-info.yaml`; pipeline được cấp quyền tối thiểu; catalog có entity đúng owner; portal trả liên kết đến cả ba đối tượng. Nếu cấp môi trường dev là bước riêng, portal nêu rõ nút “Provision dev environment” và trạng thái hiện tại.

**Kiểm tra nhận bàn giao:** người dùng clone repo, làm theo README, cài dependency, chạy test và start thành công; mở pull request đầu tiên thấy CI chạy; đội vận hành truy vấn service catalog để tìm owner, repo và dashboard. Nếu bất kỳ bước bắt buộc nào không thành công, workflow báo lỗi cụ thể và hỗ trợ retry mà không tạo dịch vụ trùng.

### Checklist nghiệm thu trước khi công bố template

- [ ] Mô tả đúng đối tượng sử dụng và giới hạn của template; tham số có validation server-side.
- [ ] Render sinh cây file gọn, không có placeholder bị sót, secret hoặc tham chiếu giả không giải thích.
- [ ] Repo mới có owner, branch protection, quyền truy cập và metadata catalog hợp lệ.
- [ ] Tài liệu chạy cục bộ, lint/test/build và đường dẫn triển khai dev được kiểm chứng.
- [ ] CI/CD áp dụng quyền tối thiểu, phiên bản dependency được kiểm soát và policy bảo mật cần thiết.
- [ ] Lỗi một phần, retry, idempotency và đường dẫn hỗ trợ được thiết kế/kiểm thử.
- [ ] Template có version, changelog, owner, bộ kiểm thử và kế hoạch nâng cấp các repo đã sinh.
- [ ] Đã xác định cách đo time-to-first-green-build, thành công và mức phải sửa thủ công.

Một **project template tốt** đưa lập trình viên đến một repository vận hành được theo chuẩn tổ chức, với ít quyết định hành chính nhất có thể. Trong IDP, chất lượng của template được chứng minh bằng khả năng tự phục vụ thành công, sự nhất quán của chính sách và thời gian từ ý tưởng đến dịch vụ đầu tiên chạy được.
