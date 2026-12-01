# Liên kết môi trường với phiên bản ứng dụng và tài nguyên phụ thuộc

Một dịch vụ phần mềm không chạy độc lập. Phiên bản ứng dụng cần một tập cấu hình, quyền truy cập, tài nguyên hạ tầng và dịch vụ phụ thuộc phù hợp để hoạt động trong từng môi trường. Khi triển khai từ development sang staging rồi production, nhóm phát triển cần biết chính xác phiên bản nào đang chạy, phiên bản đó tương thích với database, message broker và API nào, cũng như cấu hình nào được áp dụng ở mỗi nơi.

Trong Internal Developer Platform (IDP), môi trường không chỉ là một nhãn như `dev`, `staging` hoặc `prod`. Nó là một tập hợp có định danh, chính sách, cấu hình, tài nguyên, quyền và quan hệ phụ thuộc. Service catalog, deployment workflow và resource inventory cần liên kết các thành phần này để người dùng có thể truy vết một release từ mã nguồn tới môi trường đang chạy.

Với `DEVOPS_INTERNAL_DEVELOPER_PLATFORM`, liên kết đúng môi trường, phiên bản ứng dụng và tài nguyên phụ thuộc giúp giảm lỗi do cấu hình sai, phát hiện thay đổi không tương thích, triển khai có thể lặp lại và xử lý rollback có cơ sở. Bài học này trình bày mô hình môi trường, release manifest, cách quản lý dependency và các bước promotion giữa môi trường.

## 1. Môi trường là một đơn vị triển khai có ngữ cảnh

Môi trường (environment) là phạm vi mà một ứng dụng hoặc nhóm dịch vụ được triển khai và vận hành với cấu hình, quyền, dữ liệu và tài nguyên xác định. Môi trường thường đại diện cho một giai đoạn trong vòng đời phát triển, một ranh giới vận hành hoặc một miền cách ly.

Các môi trường phổ biến:

| Môi trường | Mục đích chính | Đặc điểm thường gặp |
|---|---|---|
| Local | Phát triển và kiểm tra trên máy lập trình viên | Dữ liệu mẫu, dependency giả lập hoặc chạy cục bộ, vòng lặp phản hồi nhanh |
| Development | Tích hợp thay đổi thường xuyên | Có thể thay đổi liên tục, tài nguyên nhỏ, dữ liệu không dùng cho production |
| Test / QA | Kiểm thử chức năng và chất lượng | Cấu hình kiểm thử, dữ liệu có thể tái tạo, tích hợp với hệ thống test |
| Staging / Pre-production | Xác minh release trong điều kiện gần production | Phiên bản, cấu hình triển khai và dependency tương đồng production ở những điểm quan trọng |
| Production | Phục vụ người dùng hoặc nghiệp vụ thật | Yêu cầu độ tin cậy, bảo mật, quan sát, backup và kiểm soát thay đổi cao hơn |
| Ephemeral / Preview | Kiểm thử một nhánh, pull request hoặc thay đổi tạm thời | Có thời hạn, tự động tạo và thu hồi, dữ liệu giới hạn |

Không phải tổ chức nào cũng cần tất cả các môi trường hoặc dùng cùng tên. Một số nhóm có sandbox riêng; một số hệ thống có nhiều vùng production; một số dịch vụ triển khai theo tenant hoặc theo cell. Điều quan trọng là định nghĩa rõ mục đích, ranh giới và chính sách của từng môi trường.

### 1.1. Môi trường không chỉ là một cluster

Một môi trường có thể gồm nhiều loại thành phần:

- Một hoặc nhiều workload ứng dụng.
- Database, cache, queue, object storage và các dịch vụ dữ liệu.
- Network, DNS, load balancer và endpoint.
- Secret, certificate, service account và quyền truy cập.
- Cấu hình runtime, feature flag và tham số ứng dụng.
- Pipeline, policy, dashboard, alert và runbook.
- Metadata về owner, phiên bản, vùng triển khai và trạng thái.

Một cluster Kubernetes có thể chứa nhiều môi trường logic qua namespace, nhưng không nên mặc định namespace tự tạo ra mọi ranh giới cần thiết. Quyền, network policy, secret, quota, dữ liệu và quy trình triển khai vẫn cần được thiết kế riêng. Ngược lại, một môi trường production có thể trải trên nhiều cluster hoặc nhiều vùng.

### 1.2. Định danh môi trường ổn định

Mỗi môi trường nên có ID ổn định, owner, loại môi trường, phạm vi và trạng thái vòng đời. Không nên liên kết tài nguyên chỉ bằng tên hiển thị vì tên có thể thay đổi hoặc trùng giữa các nhóm.

Ví dụ:

```yaml
environment_id: env-invoice-staging
name: staging
service_id: svc-invoice-api
class: pre-production
owner_team: team-finance
region: region-a
status: active
```

Đây là metadata minh họa. Mô hình thực tế có thể tách environment khỏi service để một môi trường phục vụ nhiều dịch vụ. Dù chọn mô hình nào, catalog cần thể hiện được quan hệ giữa môi trường, dịch vụ, owner và tài nguyên.

## 2. Phiên bản ứng dụng và artifact bất biến

Phiên bản ứng dụng mô tả một bản phát hành cụ thể. Trong quy trình CI/CD hiện đại, mã nguồn được build thành artifact như container image, package hoặc binary. Artifact nên được xác định bằng định danh bất biến, chẳng hạn digest của image hoặc checksum của package.

Một release có thể gồm:

- Commit hoặc source revision đã được build.
- Artifact đã tạo và chữ ký hoặc thông tin provenance.
- Phiên bản cấu hình và manifest triển khai.
- Phiên bản schema hoặc migration database liên quan.
- Phiên bản chart, module hoặc bundle triển khai.
- Các dependency bên ngoài và điều kiện tương thích.
- Kết quả kiểm thử, kiểm tra bảo mật và phê duyệt.

### 2.1. Build một lần, promote nhiều môi trường

Một nguyên tắc hữu ích là build artifact một lần rồi promote cùng artifact đó qua các môi trường. Nếu staging chạy image `invoice-api:2.4.1` nhưng production lại build lại từ tag hoặc branch khác, hai môi trường có thể chạy những binary khác nhau dù tên version giống nhau.

Sử dụng digest bất biến giúp chứng minh staging và production đang dùng cùng artifact. Cấu hình môi trường có thể khác, nhưng artifact ứng dụng phải được truy vết chính xác.

```text
Source commit
    |
    v
CI build and test
    |
    v
Immutable artifact (image digest)
    |
    +----> Deploy to development
    |
    +----> Promote same digest to staging
    |
    +----> Promote same digest to production
```

Promotion là quá trình đưa một release đã được kiểm tra sang môi trường tiếp theo, đồng thời xác minh các điều kiện của môi trường đích. Nó không nhất thiết có nghĩa sao chép toàn bộ cấu hình của môi trường trước.

### 2.2. Tag và digest

Tag như `latest`, `stable` hoặc `2.4.1` thuận tiện cho con người nhưng có thể được di chuyển sang artifact khác nếu registry cho phép. Digest xác định nội dung artifact cụ thể. Với production, nên ghi nhận digest đã triển khai thay vì chỉ lưu tag.

Ví dụ:

```yaml
application: invoice-api
version: 2.4.1
image: registry.example.internal/finance/invoice-api
digest: sha256:0123456789abcdef0123456789abcdef
source_commit: 4a7c91e
```

Digest trong ví dụ chỉ là chuỗi minh họa. Khi triển khai thực tế, hệ thống phải lấy giá trị thật từ registry và bảo đảm image được xác minh theo quy trình tin cậy của tổ chức.

## 3. Mô hình liên kết giữa môi trường, phiên bản và tài nguyên

Một release được triển khai vào môi trường cụ thể và sử dụng một tập tài nguyên phụ thuộc. Quan hệ này nên được lưu thành dữ liệu có thể truy vấn, thay vì chỉ nằm trong log pipeline.

Các thực thể chính:

- **Service:** đơn vị phần mềm có owner và vòng đời.
- **Environment:** phạm vi triển khai có cấu hình và chính sách riêng.
- **Release:** phiên bản ứng dụng hoặc nhóm phiên bản được triển khai.
- **Artifact:** image, package hoặc binary bất biến.
- **Resource:** database, queue, cache, storage, network và tài nguyên hạ tầng khác.
- **Dependency:** quan hệ sử dụng hoặc cung cấp giữa dịch vụ và tài nguyên.
- **Configuration set:** tập cấu hình được áp dụng cho release trong môi trường.

Một service có thể có nhiều environment; mỗi environment có nhiều lần deployment theo thời gian; mỗi deployment gắn với một release; mỗi release có thể sử dụng nhiều resource và dependency. Một số resource dùng chung giữa nhiều dịch vụ nên quan hệ resource-consumer thường là nhiều-nhiều.

```mermaid
flowchart TD
    S[Service: invoice-api] --> E1[Development]
    S --> E2[Staging]
    S --> E3[Production]
    E1 --> R1[Release 2.4.2]
    E2 --> R2[Release 2.4.1]
    E3 --> R3[Release 2.3.9]
    R1 --> A[Artifact digest]
    R2 --> A
    R3 --> B[Artifact digest cũ]
    E2 --> DB1[Database staging]
    E2 --> Q1[Queue staging]
    E3 --> DB2[Database production]
    E3 --> Q2[Queue production]
```

Sơ đồ minh họa rằng cùng một service có thể đang chạy các release khác nhau ở những môi trường khác nhau trong quá trình promotion. Mỗi môi trường cần liên kết đúng tài nguyên của nó. Không nên suy ra database production chỉ từ tên service hoặc từ cấu hình staging.

## 4. Resource inventory và dependency graph

Resource inventory ghi nhận tài nguyên được cấp và trạng thái của chúng. Dependency graph mô tả thành phần nào sử dụng hoặc phụ thuộc vào thành phần nào. Hai mô hình cần liên kết với environment và release để hỗ trợ triển khai, điều tra sự cố và thay đổi.

Ví dụ quan hệ:

- `invoice-api` trong staging **uses** `invoice-db-staging`.
- `invoice-api` trong production **uses** `invoice-db-prod`.
- `invoice-api` **publishes to** `invoice-events-staging` trong staging.
- `billing-portal` **consumes** API của `invoice-api` trong production.
- Release `2.4.1` **deployed to** `env-invoice-staging`.

Mỗi quan hệ nên có loại, chiều, định danh hai đầu, nguồn bằng chứng và thời điểm cập nhật. Quan hệ khai báo từ metadata hoặc IaC có thể mô tả dependency mong muốn; quan hệ quan sát từ telemetry cho biết kết nối thực tế. Với dependency quan trọng, cần so sánh hai nguồn và xác nhận với owner.

### 4.1. Vì sao cần dependency graph?

Dependency graph hỗ trợ:

- Xác định dịch vụ nào bị ảnh hưởng khi database hoặc queue thay đổi.
- Kiểm tra môi trường đã có đủ tài nguyên trước khi triển khai.
- Phát hiện một release trỏ nhầm tới resource của môi trường khác.
- Lập thứ tự migration và cutover.
- Xác định consumer trước khi thu hồi tài nguyên.
- Phân tích sự cố theo phiên bản và dependency.
- Tìm các tài nguyên mồ côi hoặc quan hệ không còn hợp lệ.

### 4.2. Tránh liên kết bằng tên tự do

Không nên lưu dependency chỉ dưới dạng chuỗi như `database: invoice-db`. Tên có thể trùng, đổi hoặc được tái sử dụng. Dùng `resource_id` và `environment_id` ổn định để tránh gắn nhầm database staging vào release production.

Nếu một hệ thống nguồn chưa có ID chung, cần mapping được quản lý và có chủ sở hữu. Không suy đoán quan hệ từ chuỗi tên trong lúc triển khai production.

## 5. Cấu hình riêng cho từng môi trường

Ứng dụng thường dùng cùng một artifact nhưng cần giá trị cấu hình khác nhau theo môi trường. Ví dụ, endpoint database, hostname, log level, giới hạn tài nguyên và feature flag có thể khác nhau.

Phân biệt:

- **Application artifact:** mã đã build, nên giữ nguyên khi promote.
- **Environment configuration:** giá trị phụ thuộc môi trường, được quản lý riêng.
- **Secret:** thông tin xác thực hoặc khóa, được cấp qua hệ thống quản lý bí mật.
- **Policy:** các điều kiện và giới hạn áp dụng cho môi trường.

Không nên nhúng endpoint production hoặc secret vào image khi build. Làm vậy khiến artifact gắn chặt với một môi trường và gây rủi ro nếu image được sao chép hoặc chia sẻ.

### 5.1. Cấu hình không nhạy cảm

Các giá trị như log level, feature flag mặc định, timeout, tên queue hoặc endpoint nội bộ có thể được lưu trong ConfigMap, file cấu hình hoặc hệ thống configuration management. Cần xác định nguồn có thẩm quyền và cách version hóa.

### 5.2. Secret và credential

Password, token, private key, certificate và connection string có credential cần được lấy từ secrets manager hoặc cơ chế tương đương tại runtime. Mỗi môi trường nên có secret scope và quyền riêng. Một secret staging không nên được tái sử dụng trong production.

Secret cần có owner, phạm vi, thời hạn hoặc quy tắc rotation, audit và cơ chế thu hồi. Không ghi secret vào Git, image, pipeline log hoặc release manifest.

### 5.3. Thay đổi cấu hình và release

Cấu hình có thể thay đổi độc lập với artifact, nhưng cần được truy vết. Khi một deployment thay đổi, phải biết nó dùng artifact digest nào và configuration revision nào. Nếu không lưu version cấu hình, khó tái tạo chính xác trạng thái đã chạy khi điều tra sự cố.

## 6. Ma trận tương thích giữa ứng dụng và dependency

Một release không chỉ cần đúng artifact. Nó còn phải tương thích với phiên bản runtime, database schema, message contract, API bên ngoài và các dịch vụ mà nó sử dụng.

Ví dụ, `invoice-api` phiên bản `2.4.1` có thể yêu cầu:

- Runtime Node.js phiên bản thuộc dải được hỗ trợ.
- Database engine và schema tối thiểu.
- Queue hỗ trợ loại message và schema version cụ thể.
- API của `customer-service` có contract tương thích.
- Secret và certificate còn hiệu lực.
- Cấu hình timeout và connection pool phù hợp với môi trường.

Một compatibility matrix có thể ghi:

| Thành phần | Phiên bản hiện tại | Điều kiện của release | Kết quả |
|---|---|---|---|
| Runtime | Node.js 22 | Node.js 20 hoặc 22 được hỗ trợ | Đạt |
| Database engine | PostgreSQL 16 | PostgreSQL 15 trở lên | Đạt |
| Database schema | Schema v18 | v17 trở lên | Đạt |
| Queue contract | `invoice-event` v3 | v2 hoặc v3 | Đạt |
| Customer API | v4 | v4 trở lên | Đạt |
| Secret version | `invoice-db-cred` v7 | Credential hiện hành, chưa hết hạn | Cần xác minh tại runtime |

Các phiên bản trong bảng chỉ minh họa. Compatibility matrix thực tế phải dựa trên hợp đồng của ứng dụng và dependency, không nên lấy ví dụ này làm yêu cầu công nghệ.

### 6.1. Contract của API và message

Nếu ứng dụng gọi API của dịch vụ khác, cần biết phiên bản contract và quy tắc tương thích. Thay đổi breaking có thể khiến release mới không hoạt động với dependency cũ. Với message queue, producer và consumer có thể được triển khai ở thời điểm khác nhau; schema cần hỗ trợ giai đoạn chuyển tiếp.

### 6.2. Database schema và migration

Release có thể yêu cầu schema mới. Cần liên kết migration với release, xác định schema hiện tại, schema đích và khả năng tương thích giữa phiên bản ứng dụng cũ và mới. Ưu tiên migration theo từng giai đoạn để tránh yêu cầu tất cả consumer nâng cấp cùng lúc.

### 6.3. Runtime và thư viện hệ thống

Runtime, base image, agent bảo mật, sidecar hoặc thư viện native cũng là dependency. Nếu runtime bị ngừng hỗ trợ hoặc image nền có lỗ hổng, cần biết release và môi trường nào còn sử dụng chúng.

## 7. Release manifest: mô tả một lần triển khai

Release manifest là bản ghi mô tả những thành phần và cấu hình cần thiết để triển khai một release vào môi trường. Nó giúp workflow, service catalog và đội vận hành truy vết trạng thái.

Một manifest có thể bao gồm:

- Service ID và environment ID.
- Release ID, application version và artifact digest.
- Source commit và build provenance.
- Configuration revision.
- Phiên bản IaC, chart hoặc deployment bundle.
- Dependency và compatibility requirements.
- Database migration version.
- Kết quả kiểm thử và policy evaluation.
- Người yêu cầu, người phê duyệt và thời điểm triển khai.
- Trạng thái deployment và observed version.

Ví dụ minh họa:

```yaml
release_id: rel-invoice-api-2.4.1
service_id: svc-invoice-api
environment_id: env-invoice-staging
application:
  version: 2.4.1
  image: registry.example.internal/finance/invoice-api
  digest: sha256:0123456789abcdef0123456789abcdef
source:
  commit: 4a7c91e
configuration:
  revision: config-staging-27
infrastructure:
  bundle_version: infra-invoice-12
dependencies:
  database_resource_id: db-invoice-staging
  database_schema: 18
  queue_resource_id: queue-invoice-staging
  message_contract: 3
deployment:
  strategy: rolling
  status: succeeded
```

Đây là ví dụ rút gọn. Manifest không nên chứa password, token hoặc nội dung secret; chỉ lưu tham chiếu và version phù hợp. Các giá trị nhạy cảm được resolve từ hệ thống có thẩm quyền tại runtime.

### 7.1. Manifest mong muốn và trạng thái thực tế

Manifest có thể mô tả release mong muốn, trong khi deployment platform báo release đang chạy. Cần lưu cả hai nếu có thể xảy ra độ trễ hoặc lỗi triển khai. Giao diện nên phân biệt `desired_release` và `observed_release`.

Nếu workflow yêu cầu triển khai `2.4.1` nhưng workload vẫn chạy `2.4.0`, không nên hiển thị môi trường như đã cập nhật. Trạng thái phải phản ánh deployment chưa hoàn tất hoặc chỉ thành công một phần.

## 8. Promotion giữa các môi trường

Promotion đưa một release qua các giai đoạn kiểm thử và vận hành. Mỗi môi trường có thể áp dụng gate riêng dựa trên rủi ro.

```mermaid
flowchart LR
    A[Build artifact] --> B[Development]
    B --> C[Automated tests]
    C --> D[Staging]
    D --> E[Integration and acceptance tests]
    E --> F[Policy and release checks]
    F --> G[Production approval if required]
    G --> H[Production deployment]
    H --> I[Health and SLO verification]
```

### 8.1. Điều kiện trước khi promote

Trước khi chuyển release sang môi trường tiếp theo, kiểm tra:

- Artifact digest đúng với bản đã được kiểm thử.
- Kết quả test và scan còn hiệu lực theo policy.
- Runtime và dependency nằm trong dải tương thích.
- Cấu hình môi trường đích đã được validate.
- Tài nguyên phụ thuộc đã sẵn sàng và đúng environment ID.
- Migration có thể chạy theo thứ tự và điều kiện an toàn.
- Secret, certificate và quyền đã được cấu hình.
- Môi trường còn capacity và không có thay đổi xung đột.
- Approval hoặc change window đã đáp ứng nếu được yêu cầu.

### 8.2. Promotion không sao chép cấu hình mù quáng

Artifact có thể giữ nguyên, nhưng cấu hình và tài nguyên đích cần được resolve theo environment. Không sao chép secret, database endpoint hoặc quyền từ staging sang production. Thay vào đó, workflow lấy tham chiếu đúng từ catalog, resource inventory và secrets manager của môi trường đích.

### 8.3. Thứ tự triển khai dependency

Nếu một release cần database schema mới, queue contract mới hoặc API dependency mới, hãy xác định thứ tự triển khai. Có thể cần nâng dependency trước ứng dụng, hoặc triển khai ứng dụng tương thích với cả phiên bản cũ và mới trong giai đoạn chuyển tiếp.

Không nên chỉ dựa vào thứ tự pipeline của một repository nếu dependency thuộc nhóm khác và có vòng đời riêng. Dependency graph và compatibility contract cần cung cấp căn cứ cho thứ tự.

## 9. Quản lý cấu hình khác nhau giữa môi trường

Môi trường thường có những khác biệt hợp lệ:

| Thuộc tính | Development | Staging | Production |
|---|---|---|---|
| Replica | Ít, có thể scale về 0 | Gần production hoặc đủ cho kiểm thử | Theo tải và SLO |
| Log level | Có thể chi tiết hơn | Đủ chi tiết để kiểm thử | Theo policy và chi phí |
| Database | Dữ liệu mẫu hoặc dữ liệu giả lập | Dữ liệu test đã kiểm soát | Dữ liệu nghiệp vụ thật |
| Secret | Scope riêng cho dev | Scope riêng cho staging | Secret production được bảo vệ chặt |
| Network | Hạn chế theo nhu cầu phát triển | Gần với luồng production cần kiểm thử | Ranh giới và allowlist nghiêm ngặt |
| Autoscaling | Giới hạn thấp | Gần với cấu hình production nếu cần | Theo capacity và SLO |
| Approval | Thường ít bước hơn | Có thể yêu cầu cho thay đổi đặc biệt | Theo policy quản lý thay đổi |

Khác biệt có chủ đích cần được quản lý bằng cấu hình có version. Khác biệt vô tình (configuration drift) làm cho staging không còn đại diện tốt cho production và khiến lỗi chỉ xuất hiện sau khi release.

### 9.1. Environment parity

Environment parity là mức độ tương đồng giữa các môi trường ở những yếu tố có ảnh hưởng đến hành vi ứng dụng. Không cần mọi môi trường có cùng quy mô hoặc dữ liệu, nhưng nên giữ tương đồng ở runtime, loại dịch vụ, giao thức, cấu trúc dependency và cách triển khai nếu có thể.

Ví dụ, nếu production dùng PostgreSQL nhưng staging dùng một database khác, test tích hợp có thể không phát hiện khác biệt về transaction, index hoặc SQL behavior. Nếu production dùng queue có semantics khác staging, lỗi ordering hoặc retry có thể chỉ xuất hiện sau phát hành.

### 9.2. Không sao chép dữ liệu production tùy tiện

Staging có thể cần dữ liệu gần thực tế để kiểm thử, nhưng việc sao chép dữ liệu production phải tuân theo phân loại dữ liệu, masking, quyền, retention và chính sách bảo vệ. Nên ưu tiên dữ liệu tổng hợp hoặc dữ liệu đã được biến đổi phù hợp.

## 10. Drift giữa môi trường và cách phát hiện

Drift có thể xảy ra ở nhiều lớp:

- Artifact version không đúng với release manifest.
- Runtime hoặc base image khác phiên bản khai báo.
- Cấu hình ứng dụng bị sửa trực tiếp ngoài nguồn quản lý.
- Resource size, network rule hoặc IAM binding khác desired state.
- Database schema không khớp migration version.
- Queue hoặc API contract thay đổi mà catalog chưa cập nhật.
- Secret đã được rotate nhưng workload chưa reload hoặc chưa được restart.

Phát hiện drift cần so sánh desired state với observed state ở từng lớp. Không nên chỉ kiểm tra Git commit hoặc tag image. Deployment platform, provider API, database migration metadata, secret manager và catalog có thể cung cấp bằng chứng khác nhau.

### 10.1. Cách xử lý drift

1. Xác định trường hoặc quan hệ bị lệch.
2. Xác định nguồn có thẩm quyền của giá trị đó.
3. Tìm người hoặc workflow tạo thay đổi ngoài dự kiến.
4. Đánh giá tác động nếu tự động ghi đè hoặc khôi phục.
5. Cập nhật desired state nếu thay đổi hợp lệ; nếu không, đưa observed state về trạng thái được phê duyệt.
6. Ghi audit và xác minh các môi trường liên quan.

Không tự động sửa mọi drift mà không xem xét. Một thay đổi ngoài luồng có thể là biện pháp khẩn cấp hợp lệ; cần ghi nhận và đưa trở lại nguồn quản lý sau khi sự cố được xử lý.

## 11. Rollback và tương thích phiên bản

Rollback ứng dụng thường là triển khai lại artifact trước đó. Tuy nhiên, rollback chỉ an toàn khi dependency và cấu hình vẫn tương thích với phiên bản cũ.

Ví dụ, release mới đã thêm cột database và bắt đầu ghi dữ liệu theo định dạng mới. Nếu schema migration không tương thích ngược, triển khai lại binary cũ có thể khiến ứng dụng lỗi hoặc bỏ qua dữ liệu mới. Vì vậy, rollback cần xét cả ứng dụng, schema, message contract, cấu hình và tài nguyên.

### 11.1. Expand-and-contract migration

Một cách giảm rủi ro là chia thay đổi schema thành các giai đoạn:

1. **Expand:** thêm cấu trúc mới nhưng vẫn giữ cấu trúc cũ để phiên bản hiện tại tiếp tục chạy.
2. **Deploy compatible application:** triển khai ứng dụng có thể làm việc với cả cấu trúc cũ và mới.
3. **Migrate data:** backfill hoặc chuyển dữ liệu theo kế hoạch.
4. **Switch usage:** chuyển ứng dụng sang cấu trúc mới và xác minh.
5. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn consumer và thời gian rollback đã kết thúc.

Không nên gộp expand và contract vào một release nếu cần duy trì khả năng rollback giữa các phiên bản.

### 11.2. Rollback release manifest

Khi rollback, cần biết release trước đó gồm artifact digest, configuration revision, migration version và dependency nào. Chỉ khôi phục image tag mà không khôi phục hoặc kiểm tra cấu hình có thể tạo ra một tổ hợp chưa từng được xác minh.

### 11.3. Khi rollback không phù hợp

Nếu schema hoặc dữ liệu đã tiến triển không thể đảo ngược an toàn, có thể cần forward fix hoặc recovery plan. Quyết định này cần căn cứ vào trạng thái dữ liệu, khả năng tương thích và tác động nghiệp vụ. Không nên hứa rollback tức thì nếu migration đã thay đổi dữ liệu theo cách không thể khôi phục.

## 12. Cập nhật dependency và quản lý phiên bản dùng chung

Một ứng dụng có thể phụ thuộc vào dịch vụ do nhóm khác vận hành. Việc cập nhật dependency cần có contract, lịch tương thích và cơ chế thông báo.

Các nguyên tắc:

- Ghi phiên bản API, schema hoặc protocol mà ứng dụng đang sử dụng.
- Công bố thời gian hỗ trợ và kế hoạch ngừng phiên bản cũ.
- Dùng contract test để phát hiện breaking change.
- Có thời gian chuyển tiếp khi producer và consumer triển khai độc lập.
- Theo dõi dependency nào còn dùng phiên bản đã hết hỗ trợ.
- Liên kết release với dependency version để truy vết khi sự cố.

Với message broker, producer và consumer có thể không được triển khai cùng lúc. Schema mới nên được thiết kế tương thích trong giai đoạn chuyển tiếp; consumer cần xử lý message phiên bản cũ khi còn tồn tại trong queue. Với API đồng bộ, provider có thể duy trì nhiều phiên bản trong một thời hạn đã công bố.

## 13. Liên kết trong Service Catalog và IDP

Service catalog nên cho phép truy vấn theo service, environment và release. Một trang môi trường có thể hiển thị:

- Environment ID, loại môi trường, region và owner.
- Release mong muốn và release đang quan sát được.
- Artifact digest và source commit.
- Configuration revision và deployment bundle version.
- Database, queue, cache và tài nguyên phụ thuộc.
- Dependency contract và trạng thái tương thích.
- Migration version và trạng thái migration.
- Dashboard, log, trace, alert và runbook.
- Thời điểm triển khai, người yêu cầu và kết quả kiểm tra.

Không phải tất cả trường đều cần được hiển thị trên một màn hình. Catalog có thể cung cấp trang tổng quan và liên kết tới hệ thống chi tiết. Tuy nhiên, IDP cần lưu các định danh và quan hệ đủ để người dùng chuyển từ release tới đúng môi trường và resource.

### 13.1. Nguồn có thẩm quyền

Hãy phân định nguồn dữ liệu:

| Dữ liệu | Nguồn có thẩm quyền có thể dùng |
|---|---|
| Service ID và owner | Service catalog hoặc directory theo quy ước |
| Artifact digest | Artifact registry và build provenance |
| Desired deployment | GitOps repository hoặc deployment manifest |
| Observed deployment | Deployment platform / orchestrator |
| Resource inventory | Provisioning system hoặc cloud inventory |
| Database schema version | Migration metadata trong database hoặc release process |
| Secret version / rotation state | Secrets manager |
| Policy result | Policy engine |
| Runtime health | Observability platform |

Catalog có thể tạo bản chiếu để đọc nhanh, nhưng cần ghi nguồn và thời điểm đồng bộ. Không nên cho phép sửa một trường tổng hợp tại catalog nếu nguồn có thẩm quyền nằm ở hệ thống khác.

### 13.2. Mô hình đọc tổng hợp

Một read model có thể tổng hợp thông tin từ deployment platform, registry, inventory và policy engine theo `service_id` và `environment_id`. Mỗi trường quan trọng nên có timestamp hoặc version để giao diện biết dữ liệu có mới hay không.

Khi một nguồn chưa khả dụng, giao diện nên phân biệt “không có dependency” với “không thể lấy dữ liệu dependency”. Không nên hiển thị một trang như thể môi trường hoàn toàn khỏe mạnh khi một nguồn quan trọng chưa đồng bộ.

## 14. Quy trình triển khai và xác minh một release

Một workflow triển khai có thể gồm các bước sau:

1. Nhận release candidate và xác định artifact digest.
2. Xác thực service owner, environment owner và quyền triển khai.
3. Đọc manifest, configuration revision và dependency graph.
4. Kiểm tra compatibility matrix, policy và trạng thái resource.
5. Xác minh secret, certificate, quota và capacity của môi trường đích.
6. Chạy migration hoặc chuẩn bị dependency theo thứ tự đã xác định.
7. Triển khai artifact theo chiến lược rolling, canary hoặc blue/green phù hợp.
8. Chạy health check, smoke test và kiểm thử nghiệp vụ quan trọng.
9. Quan sát error rate, latency, saturation và tín hiệu SLO.
10. Cập nhật observed release, trạng thái môi trường và dependency relation.
11. Ghi lại kết quả, người thực hiện và thời điểm triển khai.

Nếu một bước thất bại, workflow cần lưu trạng thái từng bước, tránh đánh dấu release thành công khi chỉ một phần workload đã được cập nhật. Có thể cần dừng promotion, rollback, compensation hoặc chuyển sang xử lý thủ công tùy loại side effect.

## 15. Ví dụ xuyên suốt: `invoice-api` qua ba môi trường

Giả sử nhóm `team-finance` phát triển `invoice-api` phiên bản `2.4.1`. Dịch vụ sử dụng PostgreSQL, queue `invoice-events` và API `customer-service`.

### Development

CI tạo image digest từ commit đã review. Workflow triển khai vào môi trường development, cấp cấu hình và secret riêng, kết nối database có dữ liệu mẫu và queue development. Unit test và integration test chạy tự động. Nhóm có thể triển khai thường xuyên, nhưng vẫn cần policy về quyền, secret và tài nguyên.

### Staging

Release cùng digest được promote sang staging. Workflow kiểm tra cấu hình staging, database schema tối thiểu, queue contract và phiên bản `customer-service`. Database staging chứa dữ liệu test được kiểm soát. Nhóm chạy test tích hợp, kiểm thử tải và kiểm tra migration. Kết quả được gắn với release manifest.

### Production

Sau khi các gate đạt, release được promote tới production theo quy trình phát hành. Workflow resolve database, queue và secret production bằng ID riêng; không tái sử dụng endpoint hoặc credential staging. Nếu policy yêu cầu, người có thẩm quyền phê duyệt trước khi triển khai.

Triển khai theo canary để một phần traffic dùng release mới. Hệ thống theo dõi error rate, latency, queue lag và chỉ số nghiệp vụ. Nếu kết quả đạt, mở rộng tới toàn bộ workload và cập nhật observed release. Nếu lỗi, dừng rollout và triển khai lại phiên bản trước nếu schema và dữ liệu vẫn tương thích.

### Liên kết được lưu

Catalog ghi nhận:

- `svc-invoice-api` có các environment development, staging và production.
- Mỗi environment có release đang chạy và artifact digest tương ứng.
- Mỗi release tham chiếu configuration revision và migration version.
- Mỗi environment liên kết database, queue và dependency đúng phạm vi.
- Production có owner, runbook, dashboard và policy status riêng.

Nhờ đó, khi có sự cố, người trực có thể biết release nào đang chạy ở môi trường bị ảnh hưởng và dependency nào cần kiểm tra.

## 16. Quản lý môi trường tạm thời và vòng đời

Preview environment hoặc môi trường kiểm thử tạm thời có thể được tạo cho pull request, nhánh hoặc chiến dịch test. Chúng cần liên kết với source revision, owner, TTL, tài nguyên và dependency đã cấp.

Một môi trường tạm thời nên có:

- `environment_id` và `service_id` hoặc request ID.
- Source branch/commit hoặc pull request liên quan.
- Artifact digest và configuration revision.
- Resource ID của database, queue, namespace và endpoint.
- Owner và thời điểm hết hạn.
- Chính sách dữ liệu, secret và quyền phù hợp với môi trường tạm.
- Trạng thái cleanup và audit.

Khi hết hạn, workflow cần kiểm tra consumer, dữ liệu cần giữ, message backlog và dependency trước khi thu hồi. Không nên xóa tài nguyên chỉ dựa trên TTL nếu nó đang chứa dữ liệu cần bảo tồn hoặc đã được chuyển sang owner khác. Ngược lại, môi trường đã hết hạn cũng không nên tiếp tục tồn tại vô thời hạn vì có thể tạo chi phí và bề mặt tấn công không cần thiết.

## 17. Bảo mật và phân tách môi trường

Mỗi môi trường cần ranh giới quyền rõ ràng. Người có quyền deploy development không mặc nhiên có quyền deploy production hoặc đọc secret production.

Các kiểm soát thường cần:

- IAM role và service account riêng theo môi trường.
- Secret scope riêng và rotation theo chính sách.
- Network segmentation và kiểm soát luồng giữa các môi trường.
- Artifact promotion có provenance và chữ ký nếu quy trình yêu cầu.
- Policy kiểm tra vùng, encryption, dữ liệu, image và quyền.
- Audit cho deployment, thay đổi cấu hình và truy cập tài nguyên.
- Hạn chế sao chép dữ liệu production sang môi trường thấp hơn.
- Tách quyền người phát triển, người duyệt và người vận hành theo mức rủi ro.

Không nên xem môi trường development là vùng không cần bảo vệ. Nó có thể chứa token, mã nguồn nội bộ hoặc đường kết nối tới hệ thống thật. Quyền cần tối thiểu và giới hạn mạng phải dựa trên nhu cầu thực tế.

## 18. Đo lường chất lượng liên kết môi trường và release

Một mô hình môi trường tốt giúp trả lời nhanh release nào đang chạy, phụ thuộc nào được sử dụng và trạng thái có đúng như mong muốn hay không.

| Chỉ số | Ý nghĩa |
|---|---|
| Deployment traceability | Tỷ lệ deployment có service ID, environment ID, artifact digest và release ID đầy đủ |
| Version drift | Số môi trường có observed release khác desired release ngoài thời gian rollout cho phép |
| Configuration drift | Số cấu hình thực tế lệch khỏi revision được phê duyệt |
| Dependency compatibility failures | Số lần promotion bị chặn hoặc thất bại do dependency không tương thích |
| Environment readiness time | Thời gian từ yêu cầu tạo môi trường tới khi đủ resource và dependency |
| Promotion lead time | Thời gian từ release candidate tới khi được triển khai ở môi trường đích |
| Rollback frequency | Tần suất phải rollback hoặc forward fix sau release |
| Migration success rate | Tỷ lệ migration đạt validation và không cần recovery ngoài kế hoạch |
| Stale inventory rate | Tỷ lệ quan hệ resource hoặc environment vượt ngưỡng đồng bộ |
| Ephemeral cleanup completion | Tỷ lệ môi trường tạm được thu hồi đúng hạn và không còn resource tồn dư |

Chỉ số cần có phạm vi và quy tắc tính. Ví dụ, version drift trong thời gian rollout bình thường không nhất thiết là lỗi; cần xác định cửa sổ triển khai và thời gian hội tụ. Environment readiness cũng cần nêu rõ thời điểm bắt đầu và điều kiện được xem là sẵn sàng.

Không nên chỉ đo số lần deploy. Cần đo khả năng truy vết, mức độ tương thích, độ mới của inventory và chất lượng sau triển khai. Một release được triển khai nhanh nhưng thiếu dependency mapping hoặc không có rollback khả thi vẫn tạo rủi ro vận hành.

## 19. Những sai lầm thường gặp

**Build lại artifact ở mỗi môi trường.** Staging và production có thể chạy binary khác nhau dù cùng version tag. Hãy build một lần, ghi digest và promote cùng artifact.

**Dùng tag thay cho định danh bất biến.** Tag có thể bị di chuyển. Hãy lưu digest hoặc checksum và provenance của artifact.

**Liên kết dependency bằng tên tự do.** Tên database hoặc queue có thể trùng giữa môi trường. Hãy dùng resource ID và environment ID ổn định.

**Dùng secret chung giữa các môi trường.** Credential staging có thể mở đường tới production hoặc ngược lại. Hãy tách secret scope và quyền theo môi trường.

**Cho rằng staging giống production chỉ vì cùng tên cấu hình.** Runtime, database engine, network hoặc queue semantics có thể khác. Hãy xác định những yếu tố cần parity và kiểm thử chúng.

**Chỉ theo dõi desired state.** Manifest yêu cầu phiên bản mới nhưng workload thực tế có thể vẫn chạy phiên bản cũ. Hãy lưu và so sánh observed state.

**Bỏ qua database và message migration khi rollback.** Binary cũ có thể không tương thích schema hoặc message mới. Hãy quản lý compatibility và migration theo giai đoạn.

**Catalog không cập nhật sau deployment.** Người dùng nhìn thấy phiên bản cũ hoặc dependency không còn đúng. Hãy đồng bộ trạng thái từ deployment platform và resource inventory.

**Sao chép dữ liệu production sang staging không kiểm soát.** Điều này có thể vi phạm chính sách dữ liệu. Hãy dùng dữ liệu tổng hợp hoặc masking và kiểm soát quyền.

**Không thu hồi preview environment.** Tài nguyên, secret và endpoint tạm tiếp tục tồn tại. Hãy gắn owner, TTL và workflow cleanup có xác minh.

## 20. Danh sách kiểm tra thiết kế

### Mô hình môi trường

- [ ] Mỗi environment có ID ổn định, loại, owner và mục đích.
- [ ] Ranh giới quyền, mạng, dữ liệu và tài nguyên được xác định.
- [ ] Service catalog liên kết service với environment và resource inventory.

### Release và artifact

- [ ] Release có ID, source commit, artifact digest và provenance cần thiết.
- [ ] Artifact được build một lần và promote qua các môi trường.
- [ ] Configuration revision và deployment bundle version được ghi nhận.
- [ ] Desired release và observed release được phân biệt.

### Dependency và compatibility

- [ ] Database, queue, API, runtime và resource dependency có định danh ổn định.
- [ ] Compatibility matrix hoặc contract được kiểm tra trước promotion.
- [ ] Migration có version, thứ tự và điều kiện xác minh.
- [ ] Dependency graph phản ánh quan hệ khai báo và quan sát quan trọng.

### Cấu hình và bảo mật

- [ ] Cấu hình môi trường được quản lý và version hóa.
- [ ] Secret được tách theo môi trường và lấy từ secrets manager.
- [ ] Quyền deploy và quyền truy cập tài nguyên được giới hạn theo vai trò.
- [ ] Dữ liệu production chỉ được dùng ở môi trường khác theo chính sách.

### Triển khai và vận hành

- [ ] Promotion có gate, kiểm tra policy và điều kiện sẵn sàng.
- [ ] Có health check, smoke test và theo dõi SLO sau triển khai.
- [ ] Rollback xét cả artifact, configuration, schema và dependency.
- [ ] Catalog và inventory cập nhật observed state sau deployment.
- [ ] Môi trường tạm có TTL, owner và cleanup workflow.

## 21. Bài tập áp dụng

Chọn một dịch vụ nội bộ và mô tả ba môi trường development, staging và production. Với mỗi môi trường, ghi environment ID, release đang chạy, artifact digest, configuration revision, database, queue, secret scope và các dependency API. Vẽ dependency graph và xác định nguồn có thẩm quyền cho từng loại thông tin.

Sau đó lập kế hoạch promote một release mới từ staging lên production. Nêu các kiểm tra compatibility, policy, migration và approval cần có. Mô phỏng trường hợp deployment thành công nhưng catalog chưa cập nhật, hoặc ứng dụng mới không tương thích schema database. Xác định cách phát hiện desired/observed drift, quyết định rollback hay forward fix và cách xác minh trạng thái cuối.

## Kết luận

Liên kết môi trường với phiên bản ứng dụng và tài nguyên phụ thuộc giúp IDP quản lý release như một tập hợp có thể truy vết thay vì chỉ là một image hoặc lệnh deploy. Mỗi lần triển khai cần xác định environment ID, artifact digest, configuration revision, dependency version và trạng thái thực tế. Khi promotion dùng cùng artifact, compatibility được kiểm tra, secret và tài nguyên được phân tách theo môi trường, còn dependency graph và catalog được cập nhật sau triển khai, nhóm phát triển có thể phát hành và vận hành dịch vụ với độ tin cậy cao hơn.
