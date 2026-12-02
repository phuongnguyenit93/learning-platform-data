# Thiết lập chuẩn metadata và kiểm tra mức đầy đủ catalog

Trong module `DEVOPS_BACKSTAGE`, Software Catalog là bản đồ có cấu trúc về các thành phần phần mềm, API, hệ thống, tài nguyên và nhóm chịu trách nhiệm. Catalog chỉ hữu ích khi metadata đủ chính xác để trả lời các câu hỏi vận hành: dịch vụ này thuộc team nào, nằm trong system nào, ai chịu trách nhiệm khi có sự cố, tài liệu ở đâu, repository nào là nguồn chính và component phụ thuộc vào tài nguyên nào.

Nếu mỗi team tự đặt tên field, owner, lifecycle, tag và annotation theo cách riêng, portal sẽ có nhiều entity thiếu thông tin hoặc không thể liên kết. Vì vậy platform team cần thiết lập một metadata contract: định nghĩa field bắt buộc, vocabulary được phép, quy tắc tham chiếu entity, điều kiện áp dụng annotation, cách kiểm tra tự động và quy trình xử lý ngoại lệ. Bài học này hướng dẫn xây dựng contract đó, đo mức đầy đủ Catalog và cải thiện dữ liệu mà không biến governance thành thủ tục thủ công.

## 1. Mục tiêu quản trị metadata

Sau bài học, bạn có thể:

- Xác định metadata tối thiểu cho Component, API, Resource, System, Domain và Group.
- Phân biệt field bắt buộc theo mô hình Backstage với field bắt buộc theo chính sách nội bộ.
- Chuẩn hóa owner, lifecycle, type, system, domain, tags và integration annotations.
- Thiết kế quy tắc tham chiếu để tránh owner hoặc dependency bị mồ côi.
- Xây dựng validator chạy trong CI trước khi `catalog-info.yaml` được merge.
- Kết hợp kiểm tra cú pháp/schema với kiểm tra chính sách tổ chức.
- Đo completeness, freshness, validity và relationship coverage của Catalog.
- Thiết lập remediation, exception, ownership review và dashboard governance.

Mục tiêu không phải là làm cho mọi entity có thật nhiều metadata. Mục tiêu là có đủ dữ liệu chính xác để hỗ trợ ownership, discovery, documentation, dependency mapping, security và vận hành.

## 2. Metadata contract trong Software Catalog

Backstage lưu entity dưới dạng descriptor YAML/JSON với các phần `apiVersion`, `kind`, `metadata` và `spec`. Mỗi kind có schema và semantics riêng. Chính sách tổ chức nên mở rộng mô hình chuẩn bằng các quy tắc có thể kiểm tra, thay vì giả định mọi field đều bắt buộc giống nhau cho tất cả entity.

Ví dụ Component:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payments-api
  title: Payments API
  description: API xử lý thanh toán và trạng thái giao dịch
  tags:
    - java
    - payments
  annotations:
    backstage.io/techdocs-ref: dir: .
    github.com/project-slug: acme/payments-api
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

Trong ví dụ, `metadata.name` là định danh entity trong namespace; `spec.owner` là entity reference của team chịu trách nhiệm; `spec.system` nhóm component vào một hệ thống; `spec.lifecycle` cho biết giai đoạn vòng đời; `dependsOn` mô tả quan hệ với resource. Annotation kết nối entity với công cụ ngoài Catalog.

### 2.1. Field của mô hình Backstage và policy nội bộ

Không nên gọi tất cả quy tắc governance là “Backstage bắt buộc”. Cần phân biệt:

| Nhóm | Ví dụ | Cách áp dụng |
|---|---|---|
| Entity descriptor/schema | `apiVersion`, `kind`, `metadata.name`, cấu trúc `spec` theo kind | Catalog model/schema validation |
| Quy tắc tổ chức bắt buộc | Component production phải có owner, system và repository | Custom CI validator hoặc Catalog policy/processor |
| Quy tắc theo điều kiện | Component có TechDocs phải khai báo `backstage.io/techdocs-ref` | Conditional policy theo kind/lifecycle |
| Khuyến nghị | Có description, tags và link dashboard | Completeness score, lint warning hoặc maturity report |
| Integration-specific | Kubernetes ID, GitHub project slug, pager/on-call reference | Chỉ bắt buộc khi entity sử dụng integration tương ứng |

Backstage `catalog.rules` chủ yếu kiểm soát những kind nào được phép ingest từ location; nó không tự thực hiện toàn bộ quy tắc “Component phải có owner/system/description”. Muốn enforce metadata contract, dùng validation ở CI, custom entity policy/processor hoặc một governance service phù hợp với phiên bản Backstage đang chạy.

## 3. Thiết kế bộ metadata tối thiểu theo entity kind

Một contract thực tế nên bắt đầu nhỏ, có field bắt buộc rõ ràng và có thể mở rộng theo maturity.

| Entity kind | Field tổ chức nên yêu cầu | Mục đích |
|---|---|---|
| Component | `metadata.name`, `metadata.description`, `spec.type`, `spec.lifecycle`, `spec.owner`, `spec.system` | Tìm dịch vụ, hiểu vòng đời và xác định team chịu trách nhiệm |
| API | `metadata.name`, `metadata.description`, `spec.type`, `spec.owner`, `spec.definition` | Tìm contract và người duy trì API |
| Resource | `metadata.name`, `metadata.description`, `spec.type`, `spec.owner` | Xác định tài nguyên được quản lý và team chịu trách nhiệm |
| System | `metadata.name`, `metadata.description`, `spec.owner` | Nhóm các component/API/resource có chung mục tiêu |
| Domain | `metadata.name`, `metadata.description`, `spec.owner` | Phân chia capability hoặc business domain |
| Group | `metadata.name`, `spec.type`, profile/ownership theo directory source | Xác định team và quan hệ tổ chức |

Đây là policy đề xuất cho tổ chức, không phải schema bắt buộc giống nhau của mọi Backstage installation. Một số field như `spec.system`, `spec.lifecycle` hoặc `spec.owner` có thể tùy chọn trong entity model; tổ chức có thể nâng chúng thành bắt buộc cho một nhóm entity cụ thể.

### 3.1. Quy tắc có điều kiện

Không nên áp cùng một danh sách field cho mọi entity:

- Component `lifecycle: production` cần owner đang hoạt động, system và đường dẫn repository.
- Component `lifecycle: experimental` có thể chưa cần on-call link, nhưng vẫn cần owner chịu trách nhiệm.
- API cần `spec.definition` trỏ tới OpenAPI/AsyncAPI/GraphQL definition phù hợp.
- Component có TechDocs phải có `backstage.io/techdocs-ref` hợp lệ.
- Component chạy Kubernetes phải có quy tắc liên kết workload; component không chạy Kubernetes không cần annotation đó.
- Component tích hợp GitHub Actions phải có project slug hợp lệ; component dùng provider khác cần metadata tương ứng.
- Resource bên ngoài có thể cần environment, region hoặc account reference theo policy của tổ chức.

Ghi rõ điều kiện dưới dạng rule có thể tự động kiểm tra. Tránh yêu cầu annotation chỉ vì nó có trong template mẫu.

## 4. Chuẩn hóa owner và quan hệ tổ chức

`spec.owner` nên tham chiếu tới một entity tồn tại, thường là Group hoặc User. Ví dụ:

```yaml
spec:
  owner: group:default/payments
```

Group tương ứng:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: payments
  description: Nhóm chịu trách nhiệm nền tảng thanh toán
spec:
  type: team
  profile:
    displayName: Payments Team
  children: []
```

### 4.1. Quy tắc owner

- Dùng entity reference rõ namespace/kind/name; không chỉ ghi tên hiển thị như `Payments Team`.
- Owner phải resolve được trong Catalog sau khi ingest.
- Production component không được để owner rỗng hoặc trỏ tới Group đã ngừng hoạt động.
- Mỗi entity có một owner chính theo mô hình ownership của Catalog; nếu nhiều team cùng vận hành, ghi thêm quan hệ hoặc link liên hệ theo convention riêng.
- Không gán owner `platform` cho mọi dịch vụ chỉ để vượt CI gate.
- Đồng bộ Group/User từ nguồn danh tính chính thức nếu tổ chức đã có directory provider.

### 4.2. Ownership không đồng nghĩa với authorization

`spec.owner` trả lời “ai chịu trách nhiệm với entity?”. Nó không tự cấp quyền xem Secret, truy cập cluster hoặc deploy. Quyền thực tế phải được thực thi bởi Backstage permission policy, Kubernetes RBAC, cloud IAM, repository permission hoặc hệ thống liên quan. Không dùng metadata owner như bằng chứng duy nhất để cho phép thao tác nhạy cảm.

## 5. Chuẩn hóa lifecycle, type và taxonomy

Các giá trị tự do làm dashboard phân mảnh: `prod`, `production`, `live` có thể cùng chỉ một trạng thái nhưng bị đếm thành ba nhóm. Định nghĩa controlled vocabulary và cách chuyển đổi giá trị cũ.

Ví dụ policy lifecycle:

| Giá trị chuẩn | Ý nghĩa | Kỳ vọng quản trị |
|---|---|---|
| `experimental` | Đang thử nghiệm hoặc chưa được hỗ trợ như dịch vụ production | Có owner; có thể chưa cần on-call/SLO đầy đủ |
| `production` | Đang phục vụ workload thật | Owner hoạt động, system, tài liệu vận hành, đường hỗ trợ và criticality |
| `deprecated` | Không khuyến nghị dùng mới, đang trong kế hoạch thay thế | Có ngày sunset/owner và hướng dẫn migration |

Các giá trị trên là vocabulary ví dụ; tổ chức cần chốt định nghĩa, quy trình chuyển lifecycle và cách xử lý entity không thuộc vòng đời này. Không tự chuyển tất cả giá trị lạ thành `production` hoặc `experimental` để làm sạch thống kê.

### 5.1. Chuẩn hóa `spec.type`

Ví dụ Component type có thể gồm `service`, `website`, `library`, `worker`, `job` hoặc `tool`. Chọn tập giá trị nhỏ phản ánh cách tổ chức vận hành. Không dùng type thay cho lifecycle: `service` mô tả loại component, còn `production` mô tả vòng đời.

### 5.2. Chuẩn hóa tags

Tags hữu ích cho discovery và phân nhóm kỹ thuật. Nên định nghĩa:

- Lowercase và format nhất quán.
- Có taxonomy chủ sở hữu và quy trình thêm tag mới.
- Phân biệt tag công nghệ (`java`, `postgresql`) với capability (`payments`, `identity`) nếu cần.
- Không dùng tag thay cho field có semantics chính thức như owner, system hoặc lifecycle.
- Loại bỏ tag trùng nghĩa sau khi có mapping và thông báo cho team.

## 6. Chuẩn hóa System, Domain và dependency

System mô tả nhóm phần mềm cùng phục vụ một mục tiêu; Domain mô tả capability/business domain ở cấp cao hơn. Một Component có thể thuộc một System; System có thể liên kết Domain tùy mô hình tổ chức.

Ví dụ:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Domain
metadata:
  name: commerce
  description: Năng lực thương mại số
spec:
  owner: group:default/commerce-platform
---
apiVersion: backstage.io/v1alpha1
kind: System
metadata:
  name: payment-platform
  description: Hệ thống xử lý thanh toán
spec:
  owner: group:default/payments
  domain: domain:default/commerce
---
apiVersion: backstage.io/v1alpha1
kind: Resource
metadata:
  name: payments-database
  description: Cơ sở dữ liệu giao dịch thanh toán
spec:
  type: database
  owner: group:default/payments
  system: system:default/payment-platform
```

Component có thể khai báo:

```yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

### 6.1. Kiểm tra relationship

Một relationship có giá trị khi entity đích tồn tại và tham chiếu đúng. Governance check nên phát hiện:

- Owner reference không resolve.
- System hoặc Domain bị thiếu/không tồn tại.
- `dependsOn` trỏ tới entity đã xóa hoặc sai namespace.
- Component production không thuộc system nào theo policy.
- Dependency cycle bất thường hoặc quan hệ không còn được duy trì.

Không tự động xóa reference bị lỗi. Tạo finding, gán owner xử lý và giữ lại bằng chứng để tránh làm mất quan hệ kiến trúc hợp lệ.

## 7. Chuẩn hóa annotations và liên kết công cụ

Annotation là metadata dạng key/value dùng để tích hợp với hệ thống ngoài. Đặt tên theo namespace của provider/plugin và chỉ yêu cầu khi integration được bật.

| Annotation | Công dụng | Điều kiện áp dụng |
|---|---|---|
| `backstage.io/techdocs-ref` | Xác định source TechDocs | Entity có tài liệu TechDocs |
| `github.com/project-slug` | Liên kết repository GitHub | Repository được quản lý trên GitHub và plugin cần slug |
| `backstage.io/kubernetes-id` | Liên kết entity với workload Kubernetes theo ID | Component chạy trên Kubernetes và plugin dùng ID selector |
| `backstage.io/kubernetes-namespace` | Giới hạn namespace lookup theo cấu hình plugin | Khi convention của Kubernetes plugin yêu cầu namespace annotation |

Ví dụ:

```yaml
metadata:
  annotations:
    backstage.io/techdocs-ref: dir: .
    github.com/project-slug: acme/payments-api
    backstage.io/kubernetes-id: payments-api
    backstage.io/kubernetes-namespace: payments
```

Annotation không phải nơi lưu token, password, private key hoặc dữ liệu bí mật. Giá trị annotation thường được đọc từ Catalog và có thể xuất hiện với người dùng portal; chỉ lưu identifier hoặc locator không nhạy cảm.

### 7.1. Đừng bắt buộc integration annotation vô điều kiện

Nếu validator bắt mọi Component phải có Kubernetes ID, các service chạy serverless hoặc SaaS sẽ phải tạo giá trị giả. Dùng conditional rule dựa trên `spec.type`, tag/platform metadata hoặc một field nội bộ đã được chuẩn hóa. Rule phải xác định được bằng dữ liệu entity, không phụ thuộc suy đoán tên repository.

## 8. Định nghĩa metadata contract bằng policy

Một policy nên mô tả field, scope, điều kiện, mức độ và cách khắc phục.

| Rule ID | Scope/điều kiện | Kiểm tra | Severity |
|---|---|---|---|
| CAT-001 | Mọi entity | `metadata.name` hợp lệ và ổn định | Error/schema |
| CAT-002 | Mọi Component | Có `spec.owner` và owner resolve được | Error |
| CAT-003 | Component production | Có `spec.system` resolve được | Error |
| CAT-004 | Component | Có `spec.type`, `spec.lifecycle` trong vocabulary | Error |
| CAT-005 | Component production | Có description hữu ích | Warning hoặc Error theo adoption phase |
| CAT-006 | Component có TechDocs | `backstage.io/techdocs-ref` trỏ tới source hợp lệ | Error cho release gate |
| CAT-007 | Component GitHub-managed | `github.com/project-slug` đúng định dạng và repository tồn tại | Error |
| CAT-008 | Kubernetes workload | ID/namespace mapping hợp lệ và khớp workload | Warning/Error theo integration criticality |
| CAT-009 | Component | `spec.system` và `dependsOn` không trỏ tới entity mồ côi | Error |
| CAT-010 | Mọi entity | Không chứa credential hoặc secret trong metadata | Security block |

### 8.1. Phân cấp enforcement

- **Schema validation:** kiểm tra cấu trúc descriptor và schema của entity kind.
- **Policy validation:** kiểm tra quy tắc nội bộ, vocabulary, owner và annotation.
- **Catalog ingestion:** xác nhận entity được Catalog chấp nhận và relationship được resolve.
- **Operational reconciliation:** xác minh metadata còn đúng với repository, workload, team và nguồn danh tính thực tế.

Một descriptor có thể hợp lệ về YAML nhưng sai policy; cũng có thể qua CI nhưng Catalog ingest fail do location permission hoặc entity reference chưa tồn tại. Cần giữ các lớp kiểm tra riêng và ghi rõ lỗi thuộc lớp nào.

### 8.2. Luồng enforcement metadata

```mermaid
flowchart TD
    A[Developer cập nhật catalog-info.yaml] --> B[Pull request CI]
    B --> C[Schema validation]
    C --> D[Metadata policy checks]
    D --> E{Pass?}
    E -->|Không| F[Finding + remediation guidance]
    F --> A
    E -->|Có| G[Merge và Catalog ingestion]
    G --> H[Resolve owner/system/dependencies]
    H --> I{Relationships hợp lệ?}
    I -->|Không| J[Catalog finding / owner action]
    I -->|Có| K[Completeness dashboard]
    K --> L[Periodic reconciliation]
```

Luồng này tách kiểm tra sớm trong pull request với xác minh sau ingestion. CI ngăn lỗi mới; reconciliation phát hiện metadata đã stale hoặc sai sau khi hệ thống nguồn thay đổi.

## 9. Xây validator chạy trong CI

CI validator ngăn metadata sai được merge vào nhánh chính. Ví dụ dưới đây dùng Node.js và package `yaml` để parse file, sau đó áp dụng một số quy tắc nội bộ. Pin package trong lockfile của repository và bổ sung test cho validator.

```javascript
// scripts/validate-catalog-metadata.mjs
import { readFileSync } from 'node:fs';
import { parseDocument } from 'yaml';

const allowedKinds = new Set([
  'Component', 'API', 'Resource', 'System', 'Domain', 'Group'
]);
const allowedLifecycle = new Set([
  'experimental', 'production', 'deprecated'
]);
const allowedComponentTypes = new Set([
  'service', 'website', 'library', 'worker', 'job', 'tool'
]);

let failed = false;

function report(file, message) {
  console.error(`${file}: ${message}`);
  failed = true;
}

for (const file of process.argv.slice(2)) {
  const document = parseDocument(readFileSync(file, 'utf8'), {
    uniqueKeys: true,
  });

  if (document.errors.length > 0) {
    for (const error of document.errors) report(file, error.message);
    continue;
  }

  const entity = document.toJS();
  if (!entity || !allowedKinds.has(entity.kind)) {
    report(file, `unsupported kind: ${entity?.kind ?? 'missing'}`);
    continue;
  }

  const metadata = entity.metadata ?? {};
  const spec = entity.spec ?? {};

  if (!metadata.name) report(file, 'metadata.name is required');
  if (!metadata.description?.trim()) {
    report(file, 'metadata.description is required by platform policy');
  }

  if (entity.kind === 'Component') {
    if (!spec.owner) report(file, 'spec.owner is required');
    if (!/^group:[a-z0-9-]+\/[a-z0-9-]+$|^user:[a-z0-9-]+\/[a-z0-9-]+$/.test(spec.owner ?? '')) {
      report(file, 'spec.owner must be a qualified group/user entity ref');
    }
    if (!spec.type || !allowedComponentTypes.has(spec.type)) {
      report(file, `spec.type must be one of: ${[...allowedComponentTypes].join(', ')}`);
    }
    if (!spec.lifecycle || !allowedLifecycle.has(spec.lifecycle)) {
      report(file, `spec.lifecycle must be one of: ${[...allowedLifecycle].join(', ')}`);
    }
    if (spec.lifecycle === 'production' && !spec.system) {
      report(file, 'production Component requires spec.system');
    }
  }

  const annotations = metadata.annotations ?? {};
  if (entity.kind === 'Component' && annotations['backstage.io/techdocs-ref'] === '') {
    report(file, 'techdocs-ref must not be empty');
  }

  const serialized = JSON.stringify(entity);
  if (/(password|token|secret|private[_-]?key)\s*[:=]\s*["'][^"']+/i.test(serialized)) {
    report(file, 'possible credential found in entity metadata');
  }
}

if (failed) process.exit(1);
console.log('Catalog metadata policy checks passed.');
```

Đây là validator mẫu tập trung vào một số field. Trong production cần bổ sung kiểm tra relationship resolve, repository existence, TechDocs source path, duplicate entityRef, annotation theo provider, ngoại lệ đã phê duyệt và test fixtures. Regex dò secret chỉ là lớp phát hiện sơ bộ; dùng secret scanner chuyên dụng để bảo vệ toàn bộ repository.

### 9.1. Chạy validator trong CI

```bash
npm ci
node scripts/validate-catalog-metadata.mjs \
  catalog-info.yaml \
  components/payments-api/catalog-info.yaml \
  components/refunds-worker/catalog-info.yaml
```

Trong pipeline thực tế, lấy danh sách file thay đổi từ pull request hoặc quét toàn bộ descriptor theo lịch. Với thay đổi entity reference, nên chạy kiểm tra ở phạm vi rộng hơn để phát hiện entity phụ thuộc bị ảnh hưởng.

Ví dụ GitHub Actions:

```yaml
name: Catalog metadata policy

on:
  pull_request:
    paths:
      - '**/catalog-info.yaml'
      - 'scripts/validate-catalog-metadata.mjs'
      - 'package-lock.json'

permissions:
  contents: read

jobs:
  validate:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'
          cache: npm
      - run: npm ci
      - run: node scripts/validate-catalog-metadata.mjs catalog-info.yaml
```

Ví dụ trên chỉ truyền một file root để dễ đọc. Repository có nhiều descriptor cần bổ sung bước tìm tất cả file thay đổi và truyền từng path vào validator; không giả định mọi component đều nằm ở root.

## 10. Kiểm tra Catalog sau khi ingest

CI kiểm tra source descriptor. Catalog backend kiểm tra entity sau ingestion và tạo relationships. Sau khi đăng ký location hoặc cập nhật source, xác minh:

- Entity xuất hiện với đúng entityRef.
- `spec.owner` resolve tới Group/User mong muốn.
- System/Domain/dependency xuất hiện đúng trong graph.
- Annotation được giữ nguyên sau processor.
- Không có processing error hoặc location error.
- Entity refresh phản ánh commit mới nhất.

Có thể dùng Catalog UI để mở entity và xem metadata/relations. Với kiểm tra tự động, dùng Catalog API theo cấu hình auth của Backstage instance. Ví dụ endpoint query:

```text
GET /api/catalog/entities/by-query?filter=kind=component
```

Endpoint và cú pháp filter phụ thuộc phiên bản Catalog API; cần xác minh API reference của bản Backstage đang dùng. Không gọi API nội bộ bằng token người dùng trong frontend code hoặc log pipeline.

### 10.1. Kiểm tra relationship và owner resolution

Một file có thể ghi `spec.owner: group:default/payments` nhưng Group chưa được ingest. Khi đó descriptor vẫn có thể parse nhưng quan hệ owner không được resolve đúng. Quy trình governance nên phân biệt:

- **Syntactic valid:** file YAML và entity schema hợp lệ.
- **Policy valid:** field bắt buộc và vocabulary đúng.
- **Catalog resolved:** owner/system/dependency tồn tại và relationships được tạo.
- **Operationally verified:** owner thực sự còn chịu trách nhiệm và repository/workload liên kết đúng.

## 11. Đo mức đầy đủ Catalog

Không nên đo completeness bằng một con số duy nhất nếu không biết nó gồm những gì. Xây dashboard theo nhiều chiều.

### 11.1. Các chỉ số cốt lõi

| Chỉ số | Công thức gợi ý | Ý nghĩa |
|---|---|---|
| Required-field completeness | Số entity có đủ field bắt buộc / tổng entity thuộc scope | Mức hoàn thành metadata tối thiểu |
| Owner resolution | Số entity có owner resolve được / số entity yêu cầu owner | Ownership có thể định tuyến được |
| System coverage | Số Component thuộc system hợp lệ / số Component thuộc scope | Khả năng phân nhóm hệ thống |
| Description coverage | Số entity có description đạt policy / tổng entity | Khả năng hiểu entity khi discovery |
| TechDocs coverage | Số entity yêu cầu docs có source hợp lệ / số entity yêu cầu docs | Mức sẵn sàng tài liệu |
| Relationship validity | Số relationship resolve được / tổng relationship khai báo | Chất lượng dependency graph |
| Freshness | Số entity refresh trong SLA / tổng entity có source tự động | Mức cập nhật metadata |
| Annotation validity | Số annotation integration hợp lệ / tổng annotation thuộc scope | Khả năng tích hợp công cụ |

Ví dụ:

\[
Completeness = \frac{Entities\ passing\ all\ required\ checks}{Entities\ in\ scope}\times100\%
\]

Với 200 Component production, 184 entity có owner resolve được thì owner resolution là 92%. Không được tính entity `experimental` không yêu cầu system vào mẫu số của system coverage production nếu policy đã phân scope rõ.

### 11.2. Tách hard gate và maturity score

Một entity có thể có điểm maturity 90% nhưng thiếu owner. Với component production, thiếu owner là lỗi nghiêm trọng và không nên bị che bởi nhiều field tùy chọn đã điền.

Nên hiển thị hai kết quả:

- **Compliance gate:** PASS/FAIL cho các field và relationship bắt buộc.
- **Maturity score:** điểm tiến bộ cho metadata khuyến nghị như description, dashboard, runbook, support link và dependency detail.

Không gộp hai kết quả thành một màu xanh duy nhất.

### 11.3. Freshness và source of truth

Metadata có thể đúng tại thời điểm tạo nhưng trở nên stale khi team đổi tên, repository chuyển nơi lưu hoặc service được retire. Với từng field, xác định source of truth:

| Metadata | Source of truth gợi ý |
|---|---|
| User/Group | Identity provider hoặc directory |
| Repository | Git provider / repository settings |
| Owner | Directory/team ownership process và Catalog review |
| Lifecycle | Service owner/release governance |
| Kubernetes workload | Cluster metadata và deployment conventions |
| TechDocs reference | Repository documentation layout |
| System/Domain | Platform/business architecture governance |

Nếu có nhiều nguồn, xác định precedence và cách giải quyết conflict. Không để pipeline tự ghi đè owner do team vừa cập nhật bằng tay mà không có quy tắc đồng bộ.

## 12. Quy trình remediation và exception

Governance chỉ có hiệu quả khi người tạo entity biết cách sửa lỗi và có đường xử lý ngoại lệ rõ ràng.

### 12.1. Remediation workflow

1. Validator phát hiện lỗi và chỉ rõ file, entityRef, rule ID, field và cách sửa.
2. CI trả kết quả cho pull request hoặc tạo finding cho entity đã tồn tại.
3. Catalog owner nhận nhiệm vụ sửa metadata.
4. Team cập nhật descriptor hoặc nguồn dữ liệu đúng.
5. CI chạy lại policy checks.
6. Catalog ingest/refresh và xác minh relationships.
7. Dashboard cập nhật trạng thái sau khi dữ liệu mới được xác nhận.

Thông báo cần cụ thể. Ví dụ: “CAT-002: `default/component/payments-api` thiếu `spec.owner`; thêm entity reference tới Group đang tồn tại, ví dụ `group:default/payments`.” Tránh thông báo chung như “Catalog incomplete”.

### 12.2. Exception có thời hạn

Một số entity legacy hoặc vendor-managed không thể đáp ứng contract ngay. Exception nên ghi:

- EntityRef và rule ID được miễn.
- Lý do kỹ thuật/nghiệp vụ.
- Owner chịu trách nhiệm.
- Người phê duyệt.
- Biện pháp giảm thiểu tạm thời.
- Ngày hết hạn và kế hoạch remediation.

Exception không nên được ghi thành annotation tùy ý mà validator không hiểu. Lưu trong hệ thống governance có audit hoặc schema được kiểm soát; CI phải kiểm tra exception còn hiệu lực. Hết hạn thì policy gate quay lại trạng thái bắt buộc.

### 12.3. Enforcement theo giai đoạn adoption

| Giai đoạn | Cách thực hiện |
|---|---|
| Discover | Quét Catalog hiện tại, báo cáo lỗi, chưa block merge |
| Assist | CI warning và cung cấp template/auto-fix an toàn |
| Enforce new | Block entity mới vi phạm hard rules |
| Migrate existing | Giao remediation theo owner và deadline |
| Enforce all | Block thay đổi làm entity đang compliant trở nên invalid; xử lý legacy qua exception có hạn |

Đừng bật hard gate trên toàn Catalog trước khi đo baseline và chuẩn bị hỗ trợ migration; có thể làm tắc release của nhiều team vì lỗi metadata cũ không liên quan đến thay đổi hiện tại.

## 13. Cung cấp template để metadata đúng ngay từ đầu

Software Templates có thể tạo sẵn `catalog-info.yaml` theo contract. Template nên:

- Yêu cầu owner từ danh sách Group hợp lệ hoặc nguồn directory.
- Yêu cầu tên, description, system và loại component.
- Chọn lifecycle mặc định phù hợp, nhưng không gán `production` cho mọi service mới.
- Sinh repository annotation đúng provider.
- Sinh TechDocs reference nếu template tạo docs.
- Sinh Kubernetes ID và manifest labels nếu template tạo workload Kubernetes.
- Tạo CI validation workflow và README hướng dẫn owner.
- Không sinh credential hoặc secret trong descriptor.

Ví dụ metadata template:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: ${{ parameters.name }}
  description: ${{ parameters.description }}
  annotations:
    github.com/project-slug: ${{ parameters.repoSlug }}
    backstage.io/techdocs-ref: dir: .
spec:
  type: ${{ parameters.componentType }}
  lifecycle: experimental
  owner: ${{ parameters.owner }}
  system: ${{ parameters.system }}
```

Đây là đoạn template minh họa. Trong Software Template thực tế, `catalog-info.yaml` thường nằm trong skeleton và các giá trị được thay bằng template variables theo schema `parameters`; cần xác minh form có validation và owner/system options chỉ chứa entity hợp lệ.

## 14. Dashboard quản trị Catalog

Dashboard nên phục vụ cả platform team và từng domain/team.

| Panel | Câu hỏi cần trả lời |
|---|---|
| Catalog inventory | Có bao nhiêu entity theo kind, domain, system và lifecycle? |
| Required-field compliance | Entity nào thiếu owner/system/type/lifecycle? |
| Owner resolution | Entity nào có owner không resolve hoặc Group đã ngừng hoạt động? |
| Orphan relationships | Dependency nào trỏ tới entity không tồn tại? |
| Documentation coverage | Component production nào chưa có TechDocs hợp lệ? |
| Source freshness | Entity nào chưa refresh theo SLA hoặc location đã lỗi? |
| Integration validity | GitHub/Kubernetes/CI annotations nào sai hoặc không còn dùng? |
| Exceptions | Exception nào sắp hết hạn hoặc quá hạn? |
| Remediation aging | Finding nào chưa được xử lý theo owner/team? |

Mỗi finding cần có EntityRef, rule ID, severity, owner, detected time, last seen và remediation link. Có thể tổng hợp theo Group/System/Domain để team biết phạm vi trách nhiệm.

### 14.1. Ví dụ mục tiêu vận hành

Mục tiêu mẫu cho Catalog production:

- 100% Component production có owner resolve được.
- 100% Component production thuộc System hợp lệ.
- 95% Component production có TechDocs source hợp lệ nếu policy yêu cầu.
- 99% entity tự động ingest được refresh trong SLA.
- Không có credential trong entity metadata.
- Exception hết hạn được xử lý trong một chu kỳ governance.

Các con số là mục tiêu minh họa, không phải mặc định chung. Chọn target theo baseline, quy mô và khả năng remediation của tổ chức.

## 15. Bài thực hành: chuẩn hóa Catalog cho Payments Platform

### Bối cảnh

Catalog hiện có ba entity:

| Entity | Metadata hiện tại | Vấn đề |
|---|---|---|
| `payments-api` | Có owner, thiếu system; lifecycle ghi `prod` | Owner chưa đủ quan hệ; lifecycle ngoài vocabulary |
| `refund-worker` | Có system nhưng thiếu owner và description | Không định tuyến được trách nhiệm |
| `payments-database` | Resource có owner nhưng không có system relationship | Dependency graph thiếu liên kết |

### Bước 1 — Chốt contract

1. Chọn vocabulary lifecycle: `experimental`, `production`, `deprecated`.
2. Chọn Component type: `service`, `worker`, `job`, `library`, `website`, `tool`.
3. Xác định Group `payments` và System `payment-platform` tồn tại.
4. Quy định Component production cần owner, system, description và TechDocs theo policy.
5. Ghi rule ID, severity và remediation cho từng lỗi.

### Bước 2 — Sửa descriptor

Ví dụ `refund-worker`:

```yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: refund-worker
  description: Worker xử lý yêu cầu hoàn tiền
  annotations:
    github.com/project-slug: acme/refund-worker
    backstage.io/techdocs-ref: dir: .
spec:
  type: worker
  lifecycle: production
  owner: group:default/payments
  system: system:default/payment-platform
  dependsOn:
    - resource:default/payments-database
```

### Bước 3 — Chạy validator

Chạy validator trên ba descriptor. Xác nhận:

- `payments-api` được sửa lifecycle và bổ sung system.
- `refund-worker` có owner và description.
- `payments-database` được liên kết vào system đúng.
- Owner/system references resolve sau Catalog ingestion.
- Không có secret hoặc token trong annotations.

### Bước 4 — Kiểm tra Catalog sau ingestion

Mở từng entity trong Catalog, kiểm tra About/Relations và xác nhận các link TechDocs/repository hoạt động. So sánh kết quả Catalog với validator report; CI pass nhưng entity chưa ingest là chưa hoàn tất.

### Bước 5 — Đo completeness

Tính required-field completeness trước và sau remediation. Phân biệt hard gate với maturity score; lưu số lượng finding theo Group và thời gian xử lý.

### Bước 6 — Thiết lập remediation và exception

Tạo finding có owner và deadline cho entity legacy không thể sửa ngay. Nếu cần exception, ghi rule ID, approver, expiry và mitigation. Kiểm tra CI chấp nhận exception còn hạn và block exception hết hạn.

## 16. Những anti-pattern cần tránh

- **Bắt buộc mọi annotation cho mọi entity:** tạo metadata giả cho workload không dùng integration đó.
- **Dùng owner dạng text tự do:** không resolve được Group/User và khó định tuyến incident.
- **Gán một owner mặc định cho tất cả:** dashboard có vẻ đầy đủ nhưng ownership sai.
- **Dùng tag thay cho lifecycle/type/system:** taxonomy mất semantics và khó truy vấn.
- **Đếm field có giá trị mà không kiểm tra reference:** owner/system có thể trỏ tới entity không tồn tại.
- **Chỉ validate YAML syntax:** bỏ sót policy nội bộ và quan hệ Catalog.
- **Dùng `catalog.rules` để thay custom metadata policy:** nhầm giới hạn kind với validation field.
- **Dùng một completeness score duy nhất:** điểm cao có thể che thiếu owner hoặc dữ liệu sai.
- **Block toàn bộ Catalog ngay lập tức:** legacy metadata làm tắc adoption và release.
- **Exception không có expiry:** ngoại lệ tạm thời trở thành trạng thái vĩnh viễn.
- **Đưa secret vào annotation:** dữ liệu có thể hiển thị qua Catalog API/UI.
- **Không có source of truth:** nhiều hệ thống ghi đè owner/lifecycle/annotation lẫn nhau.

## 17. Checklist thiết lập metadata governance

### Contract và taxonomy

- [ ] Có schema/policy theo từng entity kind.
- [ ] Phân biệt field chuẩn Backstage với field bắt buộc nội bộ.
- [ ] Controlled vocabulary cho lifecycle, type, tags và domain.
- [ ] Owner reference dùng namespace/kind/name và resolve được.
- [ ] Quy tắc System/Domain/dependency được xác định.
- [ ] Annotation được yêu cầu theo điều kiện integration.
- [ ] Không lưu credential hoặc dữ liệu nhạy cảm trong metadata.

### Validation và ingestion

- [ ] CI kiểm tra YAML/entity schema và duplicate keys.
- [ ] CI kiểm tra required fields, vocabulary và conditional rules.
- [ ] CI có fixtures cho valid/invalid entity.
- [ ] Catalog ingestion được kiểm tra sau merge.
- [ ] Owner/System/Domain/dependency relationships resolve.
- [ ] Integration annotations được đối chiếu với provider thực tế.

### Completeness và remediation

- [ ] Dashboard tách compliance gate và maturity score.
- [ ] Có metric owner resolution, system coverage, docs coverage và freshness.
- [ ] Finding có entityRef, rule ID, severity, owner và remediation.
- [ ] Exception có approver, mitigation, expiry và audit.
- [ ] Có adoption phases từ discover đến enforce.
- [ ] Software Templates sinh metadata đúng contract.
- [ ] Có lịch review owner, lifecycle và source freshness.

Thiết lập chuẩn metadata giúp Software Catalog trở thành nguồn thông tin có thể tin cậy để discovery và vận hành. Hãy bắt đầu bằng contract nhỏ theo từng entity kind, dùng owner/entity reference và controlled vocabulary nhất quán, kiểm tra cả schema lẫn relationship, rồi đo completeness theo hard gate và maturity riêng. CI và Software Templates ngăn dữ liệu sai xuất hiện; Catalog ingestion và reconciliation xác nhận dữ liệu thật; remediation và exception có thời hạn giúp tổ chức cải thiện dần mà không biến governance thành rào cản cho developer.
