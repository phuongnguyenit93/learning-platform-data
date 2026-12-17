# Quản lý hạ tầng bằng mã và thay đổi cấu hình có kiểm soát

Trong nền tảng dữ liệu, một thay đổi nhỏ ở cấu hình cũng có thể gây hậu quả lớn: tăng quyền đọc của một service account, đổi đường dẫn checkpoint của Spark Streaming, chuyển bảng dbt sang schema production khác, hoặc vô tình cho phép xóa bucket raw. Nếu các thao tác chỉ được thực hiện bằng giao diện quản trị rồi truyền miệng, rất khó biết **ai đã thay đổi, vì sao, cấu hình nào thực sự được áp dụng và cách khôi phục**.

**Infrastructure as Code (IaC)** và quy trình **thay đổi cấu hình có kiểm soát** giúp mô tả trạng thái mong muốn bằng mã được quản lý phiên bản, xem trước tác động, kiểm thử chính sách, phê duyệt, triển khai và quan sát trạng thái thực tế. Bài học thuộc chương **CI và triển khai** trong module **DATA_ENGINEERING**, áp dụng cho hạ tầng kho dữ liệu/lakehouse, thu thập dữ liệu batch hoặc streaming, điều phối, kiểm tra chất lượng, lineage và vận hành bằng dbt, Spark cùng công cụ DataOps.

Các tên tài nguyên, đường dẫn, chủ sở hữu và tham số bên dưới là **tình huống minh họa**, không phải cấu hình mặc định an toàn cho mọi cloud hay môi trường. Khi thực hiện trên dự án thật, cần kiểm tra phiên bản công cụ, nhà cung cấp, yêu cầu bảo mật và giới hạn vận hành.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt IaC, cấu hình ứng dụng, mã pipeline, secret và data contract; xác định nơi quản lý mỗi loại.
2. Giải thích các khái niệm desired state, state, drift, plan, apply, reconciliation và tính idempotent.
3. Thiết kế cấu trúc repo, module và pipeline CI/CD cho các môi trường dev, staging và production.
4. Xây dựng quy trình review, kiểm thử và triển khai thay đổi có phê duyệt, kiểm soát quyền, dấu vết và phương án phục hồi.
5. Đánh giá tác động của thay đổi hạ tầng/cấu hình tới Spark, dbt, streaming, dữ liệu lịch sử, catalog và người dùng downstream.
6. Xử lý sai lệch giữa cấu hình trong Git với trạng thái thực tế mà không làm mất dữ liệu hoặc ghi đè thay đổi chưa hiểu rõ.

## 2. Cần quản lý những loại thay đổi nào?

| Loại | Ví dụ ở nền tảng dữ liệu | Nơi nên quản lý | Điều cần kiểm soát |
|---|---|---|---|
| **Hạ tầng** | VPC/subnet, bucket, warehouse, cluster, KMS key, queue, service account, policy IAM | IaC phiên bản hóa và hệ thống state phù hợp | Quyền, chi phí, xóa tài nguyên, kết nối, drift |
| **Cấu hình runtime** | Spark executor memory, số partition, retry, timeout, checkpoint, địa chỉ broker | File cấu hình có schema hoặc hệ thống cấu hình được version hóa | Phạm vi môi trường, giá trị hợp lệ, hiệu quả vận hành |
| **Logic pipeline** | SQL dbt, phép biến đổi Spark, DAG điều phối | Repo mã nguồn, package và artifact bất biến | Unit/integration test, data quality, kết quả đầu ra |
| **Data contract** | Schema/kiểu, grain, đơn vị, mức độ mới, chính sách deprecation | Hợp đồng có phiên bản và kiểm thử tương thích | Consumer, replay/backfill, ảnh hưởng nghiệp vụ |
| **Thông tin bí mật** | Mật khẩu, token API, credential, khóa riêng | Secret manager/KMS và danh tính workload | Không lưu giá trị bí mật ở Git, state, log hoặc artifact CI |
| **Chính sách** | Data classification, policy mạng, quyền bảng, retention | Policy-as-code, catalog và cơ chế thực thi | Chủ sở hữu, phê duyệt, ngoại lệ, lịch sử |
| **Dữ liệu và trạng thái xử lý** | Bản ghi, checkpoint stream, offset, snapshot bảng, file state quan trọng | Storage có cơ chế bảo vệ, backup/snapshot theo nhu cầu | Tính toàn vẹn và khả năng khôi phục; không coi là file cấu hình thông thường |

**IaC quản lý tài nguyên và thuộc tính hạ tầng**; nó không thay thế migration dữ liệu, quản trị schema, hoặc kiểm thử chất lượng. Ví dụ, sửa đường dẫn bucket đầu ra trong IaC có thể thành công trong khi Gold chưa có dữ liệu đúng kỳ. Tương tự, chạy lại Terraform không có nghĩa job Spark đã replay được dữ liệu cần thiết.

### 2.1. Desired state và imperative operation

- **Declarative / desired state:** mô tả “cần có một bucket riêng tư, mã hóa, có quyền đọc cho job đã duyệt”. Công cụ so sánh cấu hình khai báo với trạng thái có thể quan sát và tạo kế hoạch thay đổi.
- **Imperative:** mô tả tuần tự các bước thực hiện, ví dụ “tạo bucket, cập nhật policy, sau đó tạo service account”. Script kiểu này vẫn có chỗ dùng, nhưng cần tự xử lý thứ tự, chạy lại, kiểm tra trạng thái và rollback.
- **Reconciliation:** đưa trạng thái thực tế về trạng thái mong muốn khi có sai lệch trong phạm vi công cụ quản lý. Kubernetes controller thường liên tục điều hòa; Terraform thường áp dụng khi chạy `plan/apply`, không tự động liên tục nếu chưa có scheduler/workflow tương ứng.
- **Idempotency:** áp dụng cùng mục tiêu nhiều lần, khi không có thay đổi bên ngoài hoặc đầu vào mới, không tạo thêm tác dụng không mong muốn. Không được mặc định mọi lệnh tạo tài nguyên, migration hoặc data backfill đều idempotent.

## 3. Một thay đổi IaC đi qua những bước nào?

```mermaid
flowchart TD
    A["Yêu cầu thay đổi + owner + tác động"] --> B["Commit/PR IaC và cấu hình"]
    B --> C["Format, validate, scan, policy-as-code"]
    C --> D["Plan / diff tài nguyên và quyền"]
    D --> E{"Thay đổi nhạy cảm hoặc phá hủy?"}
    E -- Có --> F["Review tăng cường + phương án khôi phục"]
    E -- Không --> G["Review theo CODEOWNERS"]
    F --> H["Phê duyệt trong hệ thống CI/CD"]
    G --> H
    H --> I["Revalidate trạng thái + apply có kiểm soát"]
    I --> J["Kiểm thử sau triển khai + data quality"]
    J --> K{"Đúng kỳ vọng?"}
    K -- Có --> L["Ghi run ID, trạng thái, catalog và đóng thay đổi"]
    K -- Không --> M["Tạm dừng mở rộng, xử lý sự cố/khôi phục"]
    M --> J
```

Ở đây **plan** cho biết các thao tác dự kiến, không cam kết chắc chắn lệnh apply sẽ tạo đúng kết quả nếu trạng thái, quyền, provider hoặc tài nguyên ngoài thay đổi trong thời gian chờ. Trước khi apply phải kiểm tra drift và đảm bảo plan được duyệt vẫn áp dụng cho chính commit, workspace và state tương ứng.

### 3.1. Trạng thái của Terraform và quản lý drift

Trong Terraform, ba nguồn thông tin cần phân biệt:

1. **Configuration:** mô tả desired state trong các file `.tf` và giá trị đầu vào có kiểm soát.
2. **State:** ánh xạ tài nguyên mà Terraform quản lý tới các đối tượng hạ tầng; đây là thông tin vận hành nhạy cảm, có thể chứa cả giá trị cấu hình/secret tùy loại resource.
3. **Remote infrastructure:** tài nguyên thực trên cloud, cluster hoặc dịch vụ dữ liệu.

**Drift** xảy ra khi trạng thái thực tế khác với cấu hình hoặc state dự kiến, chẳng hạn ai đó đổi quyền bucket trực tiếp trên cloud console. Một lần `terraform plan` thường sẽ refresh thông tin để hiển thị chênh lệch; kết quả cần được hiểu **trước** khi sửa đổi. Không tự động chạy `apply` để xóa drift vì có thể xóa tài nguyên được tạo khẩn cấp hợp lệ hoặc phá vỡ dịch vụ đang dùng.

State nên được lưu tại backend được tổ chức quản lý, có **mã hóa, phân quyền tối thiểu, bảo vệ lịch sử/backup, khóa state hoặc cơ chế chống ghi đồng thời, audit và quy trình khôi phục** phù hợp với backend. Không commit `terraform.tfstate`, file kế hoạch có dữ liệu nhạy cảm hoặc thông tin xác thực vào repository. Khả năng “khóa state” và hành vi chống ghi đè phụ thuộc backend được chọn; phải xác minh chứ không mặc định.

### 3.2. Trạng thái quan trọng không nằm trong IaC state

Đối với pipeline dữ liệu, cần thêm:

- **Checkpoint/offset streaming:** xác định luồng đã xử lý đến đâu và state của phép tổng hợp có trạng thái.
- **Data snapshot/table version:** bản ghi và metadata bảng tại từng thời điểm.
- **Schema registry version/data contract:** định nghĩa mà producer/consumer đã thỏa thuận.
- **Artifact/run metadata:** commit, image digest, package version, thông số đầu vào và job run ID.

Rollback một commit IaC **không tự quay ngược** checkpoint, offset, dữ liệu đã ghi hoặc logic schema của bản ghi cũ. Các thao tác này cần kế hoạch khôi phục riêng, kiểm tra tính nhất quán và khả năng chạy lại không nhân đôi dữ liệu.

## 4. Thiết kế ranh giới repo và module IaC

Một cấu trúc mẫu:

```text
data-platform/
├── infra/
│   ├── modules/
│   │   ├── lake-storage/
│   │   ├── spark-compute/
│   │   ├── warehouse-access/
│   │   └── observability/
│   └── environments/
│       ├── dev/
│       ├── staging/
│       └── prod/
├── config/
│   ├── schemas/
│   │   └── pipeline-config.schema.json
│   └── pipelines/
│       └── orders/
│           ├── base.yml
│           ├── dev.yml
│           ├── staging.yml
│           └── prod.yml
├── pipelines/
│   ├── spark-orders/
│   ├── dbt-orders/
│   └── orchestration/
├── policies/
│   ├── iam/
│   ├── network/
│   └── deployment/
├── tests/
│   ├── infrastructure/
│   ├── contracts/
│   └── integration/
└── .github/
    ├── workflows/
    └── CODEOWNERS
```

Thư mục minh họa; có thể tách thành các repo độc lập nếu ownership, nhịp phát hành và mức độ rủi ro đòi hỏi. Ranh giới quan trọng hơn tên thư mục:

| Ranh giới | Thành phần sở hữu | Quy tắc |
|---|---|---|
| **Module hạ tầng dùng chung** | Data Platform | Cung cấp interface ổn định, input validation, default an toàn, changelog và kiểm thử. |
| **Khai báo theo môi trường** | Nhóm vận hành hạ tầng có quyền tương ứng | Khai báo phiên bản module, biến môi trường, kích thước tài nguyên và policy được duyệt. |
| **Pipeline ứng dụng** | Nhóm Data Engineering/domain | Chịu trách nhiệm logic, schema, data quality và hành vi khi cấu hình thay đổi. |
| **Data contract** | Producer + data owner | Thông báo breaking change, xác nhận consumer và phương án chuyển đổi. |
| **Quyền truy cập và phân loại** | Security/Governance cùng data owner | Phê duyệt quyền nhạy cảm; kiểm tra sự đồng bộ giữa IAM, catalog và classification. |

**Tách môi trường chỉ bằng workspace hoặc một biến `environment` chưa chắc là cô lập đầy đủ.** Với production, cần cân nhắc tài khoản/project, credentials, state backend, mạng, khóa, bucket và chính sách phê duyệt riêng. Dev/staging không được dùng cùng service account có thể xóa tài nguyên production.

### 4.1. Thiết kế module có đầu vào và đầu ra rõ

Module `lake-storage` có thể nhận: `name`, `classification`, `environment`, `kms_key_id`, `retention_days` và danh sách workload được phép. Điều quan trọng là module **không tự nới quyền công khai chỉ vì người dùng không truyền đủ biến**.

Một đoạn Terraform HCL minh họa kiểm tra biến đầu vào, **có thể dùng trong module có resource phù hợp**:

```hcl
variable "environment" {
  description = "Môi trường triển khai"
  type        = string

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment phải là dev, staging hoặc prod."
  }
}

variable "retention_days" {
  description = "Thời gian lưu giữ được data owner phê duyệt"
  type        = number

  validation {
    condition     = var.retention_days >= 1
    error_message = "retention_days phải từ 1 trở lên."
  }
}
```

Đây chỉ là **kiểm tra hình thức của input**, không thay chính sách retention thực tế hoặc quy định riêng theo phân loại dữ liệu. Khi nối với resource thật cần thêm quyền truy cập, mã hóa, logging, chặn public access, bảo vệ xóa và kiểm thử provider/phiên bản. Thay đổi `retention_days` còn có thể tác động tới dữ liệu đã lưu hoặc nghĩa vụ giữ dữ liệu, nên có thể cần phê duyệt riêng.

### 4.2. Pin phiên bản module và công cụ

Một môi trường production nên tham chiếu **module đã được phát hành và thử nghiệm**, thay vì tự động lấy nhánh phát triển:

```hcl
# Minh họa tham chiếu module Git; URL không trỏ tới repo thật.
module "orders_bronze" {
  source = "git::https://git.example.org/platform/terraform-modules.git//lake-storage?ref=v1.3.2"

  environment    = "prod"
  retention_days = 90
}
```

Đoạn trên chưa thể `apply` độc lập vì module chỉ là địa chỉ minh họa và interface đầy đủ chưa được khai báo. Trong dự án thật, cần pin version/commit của module, provider và CLI theo chính sách; commit file khóa dependency thích hợp, kiểm tra chữ ký/digest nếu chuỗi cung ứng hỗ trợ. Tag Git có thể bị di chuyển nếu không có bảo vệ; commit hash hoặc registry phát hành bất biến giúp tăng khả năng tái hiện.

## 5. Phân biệt base config, environment config và secrets

Cấu hình triển khai tốt phải cho phép cùng artifact chạy trong nhiều môi trường mà không buộc sửa mã:

```yaml
# config/pipelines/orders/base.yml — ví dụ học tập
pipeline: orders_daily
data_contract_version: 2
quality:
  order_id_not_null: critical
  amount_nonnegative: critical
spark:
  shuffle_partitions: 120
  timezone: UTC
runtime:
  retries: 2
  timeout_minutes: 60
```

```yaml
# config/pipelines/orders/prod.yml — chỉ override giá trị hợp lệ
environment: prod
spark:
  shuffle_partitions: 240
runtime:
  retries: 3
  timeout_minutes: 90
storage:
  silver_table: silver.orders
  checkpoint_location: s3://example-prod-checkpoints/orders/v2/
```

Hai tài liệu trên là **mẫu cấu hình nội bộ**, không phải cú pháp cấu hình trực tiếp của Spark hoặc dbt. Tên bucket `example-prod-checkpoints` là giá trị giả định; khi dùng thật phải có chính sách quyền, mã hóa và cách quản lý state streaming. Bộ đọc cấu hình cần định nghĩa **quy tắc merge** rõ ràng: khi override một đối tượng lồng nhau, các key không được truyền có giữ lại từ base hay bị thay thế? Nếu không thống nhất, việc thay đổi một giá trị có thể làm mất các giá trị an toàn khác.

Thứ tự áp dụng có thể quy định: `base` → `environment` → tham số của lần chạy được cho phép. Mọi giá trị cuối cùng phải qua **schema validation, type/range checks, policy checks** và được lưu cùng run metadata (đã loại secrets) để tái hiện. Không chấp nhận override tùy ý của tham số nhạy cảm như `checkpoint_location`, `security_mode` hoặc vùng Gold production từ notebook/CLI cá nhân.

### 5.1. Secret phải được tham chiếu, không được lưu giá trị thật

Giả sử ingestion cần credential của broker. Trong file cấu hình chỉ lưu **tên tham chiếu** tới secret:

```yaml
ingestion:
  broker_endpoint: broker.internal.example:9093
  credentials_ref: secret-manager://prod/data/orders-consumer
  tls_required: true
```

`credentials_ref` là quy ước minh họa, không phải URI được mọi secret manager hiểu. Runtime identity phải được cấp quyền đọc đúng secret bằng cơ chế của nền tảng, ưu tiên thông tin xác thực ngắn hạn khi khả thi. **Đánh dấu biến Terraform là `sensitive` chỉ giúp giảm hiển thị ở một số output**, không bảo đảm secret không nằm trong state, log hoặc plan; không truyền secret thật qua resource nếu có cơ chế tham chiếu hoặc data-plane identity tốt hơn.

### 5.2. Những tham số đặc biệt nhạy cảm trong Data Engineering

| Thành phần | Thay đổi cấu hình | Rủi ro cần đánh giá trước deploy |
|---|---|---|
| **Spark batch** | Executor memory, số worker, shuffle partitions | OOM, tăng chi phí, thay đổi hiệu năng và thời gian đạt SLO. |
| **Spark Structured Streaming** | Checkpoint path, state store, watermark, output mode | Mất khả năng resume, kết quả khác lịch sử, replay trùng hoặc thiếu dữ liệu. |
| **Kafka/stream processor** | Consumer group, offset reset, topic, partitions | Đọc lại/bỏ qua message, thay đổi thứ tự xử lý theo partition, ảnh hưởng sink idempotency. |
| **dbt** | Target/profile, warehouse, schema, materialization | Ghi nhầm môi trường, full refresh làm thay nội dung bảng, tăng chi phí hoặc mất dữ liệu. |
| **Orchestrator** | Retry, schedule, concurrency, timeout, catchup/backfill | Chạy trùng, dồn lịch, ghi dữ liệu hai lần hoặc chậm dữ liệu. |
| **Lakehouse/warehouse** | Table format, retention, quyền, cluster, storage path | Phá schema, retention ngoài ý muốn, vi phạm quyền hoặc ảnh hưởng consumer. |
| **Catalog/observability** | Data owner, lineage endpoint, alert threshold | Mất dấu vết, cảnh báo sai hoặc gắn nhãn chứng nhận không còn đúng. |

**Không coi các thông số này như mọi biến môi trường thông thường.** Ví dụ thay `shuffle_partitions` chủ yếu là thay đổi tài nguyên và phân hoạch thực thi; thay `checkpoint_location` của một streaming query có trạng thái có thể thay đổi điểm khôi phục, nên phải được đánh giá như thay đổi dữ liệu có ảnh hưởng lâu dài.

## 6. Tổ chức CI: kiểm tra sớm trước khi tạo plan

Mỗi pull request thay IaC/cấu hình nên có các lớp kiểm tra:

| Lớp kiểm tra | Nội dung | Tiêu chí dừng |
|---|---|---|
| **Format và cú pháp** | `terraform fmt -check`, `terraform validate`, lint YAML/JSON, cấu trúc module | File không parse/validate được. |
| **Dependency/supply chain** | Kiểm tra nguồn provider/module, phiên bản khóa và artifact nguồn | Phiên bản không được phép hoặc nguồn không đáng tin. |
| **Secret scanning** | Phát hiện token, private key, credential hoặc thông tin thật trong diff | Có secret/giá trị nhạy cảm không được phép. |
| **Policy-as-code** | Cấm storage public, thiếu encryption, IAM wildcard, mở egress bất thường, thiếu tag/owner | Vi phạm policy bắt buộc. |
| **Plan/diff** | Phân loại `create`, `update`, `replace`, `destroy`, thay quyền và networking | Có thay đổi ngoài phạm vi hoặc thao tác phá hủy chưa được duyệt. |
| **Data/consumer impact** | Xác định pipeline, checkpoint, table, SLO, contract, dashboard bị ảnh hưởng | Không có kế hoạch cho consumer/data migration khi cần. |
| **Review & release gate** | CODEOWNERS, quyền người duyệt, cửa sổ deploy, kế hoạch rollback/recovery | Thiếu phê duyệt có trách nhiệm. |

Ví dụ lệnh kiểm tra Terraform cho **một môi trường đã cấu hình backend đúng**:

```bash
terraform fmt -check -recursive
terraform init -input=false
terraform validate
terraform plan -input=false -out=reviewed.tfplan
terraform show -no-color reviewed.tfplan
```

Đây là **chuỗi lệnh minh họa**; không chạy trực tiếp trên máy phát triển khi thiếu quyền hoặc state/provisioning context. File plan có thể chứa thông tin nhạy cảm, không upload công khai hoặc ghi toàn bộ ra PR. Cần dùng backend và identity dành cho tác vụ plan; ở pipeline thật có thể chuyển plan sang JSON để policy engine đánh giá nhưng phải xử lý nó như artifact nhạy cảm.

### 6.1. Tại sao `plan` chưa phải phê duyệt đầy đủ?

Một dòng “`~ resource updated in-place`” có thể bao gồm đổi quyền truy cập, cấu hình logging hoặc policy mạng. Một dòng “`-/+ replace`” có thể xóa rồi tạo lại cluster, database hoặc storage có dữ liệu. Reviewer cần xem:

1. **Đúng phạm vi:** những resource và môi trường nào bị ảnh hưởng?
2. **Đúng ý nghĩa:** điều gì thay đổi với đường dữ liệu, người dùng và cam kết chất lượng?
3. **Đúng rủi ro:** có destroy/replace, mở public, đổi IAM, retention, encryption, checkpoint, bảng đích hoặc schema không?
4. **Đúng thời điểm:** dữ liệu đang được nạp/streaming ra sao, có cửa sổ bảo trì hoặc khôi phục được không?
5. **Đúng bằng chứng:** policy checks, test, owner approval và tài liệu rollback/recovery đã sẵn sàng chưa?

Không tắt guard hay đánh dấu `ignore_changes` chỉ để làm cho plan “sạch” khi chưa xác định vì sao drift xuất hiện. `lifecycle.prevent_destroy` có thể giúp chặn một số thao tác xóa trong Terraform khi resource vẫn được cấu hình như vậy, nhưng **không phải bảo vệ tuyệt đối** trước thay đổi ngoài Terraform hoặc việc bỏ khai báo resource; vẫn cần lớp bảo vệ của cloud và phân quyền phù hợp.

## 7. CD: triển khai cùng artifact, theo môi trường và quyền tối thiểu

Một chuỗi triển khai thường có các bước:

1. **PR:** lint/validate/security scan, plan trong môi trường tương ứng, phân tích tác động và review.
2. **Merge:** khóa đúng commit và phiên bản module/provider; build/publish artifact có digest, lưu metadata CI.
3. **Dev/staging:** triển khai bằng danh tính của môi trường đó; chạy smoke test, kiểm thử kết nối, IAM và data quality với dữ liệu phù hợp.
4. **Production approval:** phê duyệt từ đúng owner, kiểm tra lại drift/plan, bảo đảm không có một apply khác đang tranh chấp state.
5. **Production apply:** runner được kiểm soát, quyền có giới hạn, log/audit, retry có quản lý. Không cấp secret production cho các job PR từ mã chưa tin cậy.
6. **Post-deploy verification:** so sánh desired và actual state, kiểm tra Spark/dbt/orchestrator, lineage, chất lượng dữ liệu và SLO.
7. **Đóng thay đổi hoặc xử lý sự cố:** lưu run ID, plan được duyệt, commit, kết quả kiểm thử, người duyệt và tình trạng phục hồi.

**Promote cùng artifact** nghĩa là image/JAR/wheel hoặc module version đã qua kiểm thử phải là artifact được đưa lên production, chỉ thay giá trị cấu hình theo môi trường có kiểm soát. Với IaC, vẫn cần tạo lại/kiểm tra plan cho production vì state và tài nguyên khác staging.

### 7.1. Mẫu GitHub Actions tối giản cho kiểm tra PR

Đoạn ví dụ sau minh họa **job kiểm tra tĩnh cho IaC**, không triển khai tài nguyên và không dùng credential production:

```yaml
# .github/workflows/terraform-check.yml — minh họa
name: Terraform checks
on:
  pull_request:
    paths:
      - "infra/**"
      - ".github/workflows/terraform-check.yml"

jobs:
  validate:
    runs-on: ubuntu-latest
    permissions:
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: hashicorp/setup-terraform@v3
      - name: Check format
        working-directory: infra
        run: terraform fmt -check -recursive
      - name: Validate module syntax
        working-directory: infra/modules/lake-storage
        run: |
          terraform init -backend=false -input=false
          terraform validate
```

Ví dụ này giả định có module ở đúng đường dẫn và phiên bản action được phép trong tổ chức; khi triển khai thật nên **pin action theo commit SHA được duyệt** và xác minh toolchain đã khóa phiên bản. `terraform validate` ở module có thể còn cần provider download hoặc giả lập inputs; chạy validate không bảo đảm plan cho production đạt. Một workflow apply cần được viết riêng, có environment protection, identity ngắn hạn (ví dụ OIDC nếu phù hợp), plan/check và bảo vệ state.

### 7.2. Phê duyệt thay đổi nhạy cảm

Nên yêu cầu đánh giá tăng cường đối với:

- Xóa hoặc thay thế bucket, bảng dữ liệu, state backend, KMS key, database hay cluster có trạng thái.
- Đổi quyền IAM, policy public, mạng/egress, secret access hoặc điều kiện mã hóa.
- Thay checkpoint/offset/consumer group, retention, TTL, warehouse target hoặc `full_refresh`.
- Thay đổi làm biến động chi phí, concurrency, lịch load hoặc khả năng đáp ứng SLO.
- Thay đổi schema/contract có thể phá downstream, đặc biệt với dữ liệu được chứng nhận.

Không phải mọi thay đổi đều cần cùng mức review. Có thể phân tầng mức rủi ro và tự động hóa phần an toàn, nhưng mọi ngoại lệ phải có **người sở hữu, phạm vi, thời hạn và dấu vết**.

## 8. Rollback cấu hình khác với khôi phục dữ liệu

Trong phần mềm ứng dụng, rollback thường là triển khai phiên bản cũ. Với nền tảng dữ liệu, phải tách các tình huống:

| Trường hợp | Biện pháp thường cân nhắc | Vì sao không thể chỉ revert Git? |
|---|---|---|
| Tăng số worker khiến chi phí cao | Revert cấu hình compute, triển khai lại và theo dõi SLO | Job đang chạy có thể cần dừng/khởi động lại có kiểm soát. |
| Đổi sai schema đích dbt | Dừng publish, phục hồi quyền và cấu hình, đối soát bảng đã ghi | Bản ghi có thể đã được ghi vào đích sai hoặc overwrite. |
| Đổi checkpoint của Spark Streaming | Khôi phục checkpoint đúng và xem xét tương thích query/state | Đường checkpoint mới có thể gây replay/skip; state có thể không tương thích khi thay logic. |
| Bucket hoặc bảng bị xóa | Áp dụng runbook restore từ snapshot/version/backup nếu sẵn có | IaC có thể tạo lại tài nguyên rỗng, không tạo lại dữ liệu. |
| Đổi retention sai | Ngăn thay đổi tiếp diễn, đánh giá dữ liệu đã bị xóa và chính sách khôi phục | Dữ liệu hết hạn có thể không còn khả năng khôi phục. |
| Thay schema/contract breaking | Duy trì giao diện cũ, migration consumer, backfill và đối soát | Dữ liệu mới có thể không đọc được bằng phiên bản cũ hoặc đã đổi nghĩa. |

**Rollback cần được thử nghiệm ở mức phù hợp.** Với workload trạng thái, phải xác nhận cả mã, cấu hình, dữ liệu, checkpoint, schema và quyền. Khi không thể rollback an toàn, cần tiến hành **roll-forward** bằng sửa đổi bổ sung, hoặc chạy quy trình phục hồi có phê duyệt. Mục tiêu là khôi phục tính đúng đắn của dữ liệu, không chỉ đưa dashboard về trạng thái xanh.

### 8.1. Phân loại thay đổi theo khả năng phục hồi

- **Có thể đảo ngược dễ:** thay alert threshold, một số kích thước compute hoặc giới hạn concurrency trong phạm vi được phép.
- **Đảo ngược có điều kiện:** thay cluster type, policy mạng, SQL materialization hoặc kết nối tới warehouse; cần kiểm tra trạng thái và tác động tới workload.
- **Khó hoặc không thể đảo ngược hoàn toàn:** xóa dữ liệu, rút ngắn retention khi dữ liệu đã bị dọn, thay format/state streaming không tương thích, ghi đè bảng không có snapshot.

Những thay đổi thuộc nhóm cuối nên có backup/snapshot phù hợp, rehearsal, gate phê duyệt mạnh hơn và kế hoạch giảm ảnh hưởng trước khi thực hiện.

## 9. Drift, hotfix và quản lý ngoại lệ

Một lỗi production có thể cần hotfix bằng giao diện cloud hoặc câu lệnh quản trị. Khi đó:

1. Ghi lại **mục đích, thời điểm, người thực hiện, tài nguyên và sự khác biệt**.
2. Áp dụng quyền tạm thời, giới hạn thời gian và giữ audit; bảo vệ state/data trước thao tác phá hủy.
3. Sau khi ổn định, so sánh IaC với trạng thái thật; quyết định **đưa thay đổi hợp lệ trở lại mã** hoặc **khôi phục trạng thái khai báo** bằng PR được duyệt.
4. Chạy lại plan/policy tests trên state thật, kiểm tra không làm mất cấu hình khẩn cấp cần thiết.
5. Đóng sự cố khi tài liệu, quyền, cấu hình và dashboard vận hành đã đồng bộ.

Không nên xóa hoặc sửa Terraform state bằng tay chỉ để làm hết cảnh báo drift. Các lệnh import/move state hay thay đổi địa chỉ resource có thể cần trong quá trình refactor nhưng phải theo runbook của phiên bản công cụ, có backup và review. Nếu state backend không sẵn sàng hoặc đang khóa vì tác vụ khác, ưu tiên xác minh và giải quyết nguyên nhân thay vì tắt locking.

### 9.1. Theo dõi các chỉ số vận hành thay đổi

| Chỉ báo | Câu hỏi giám sát |
|---|---|
| Drift tồn tại | Có tài nguyên nào lệch cấu hình đã duyệt, trong bao lâu, mức độ nhạy cảm ra sao? |
| Tỷ lệ change failure | Bao nhiêu lần triển khai gây lỗi cần hotfix hoặc rollback? |
| Thời gian phục hồi | Sự cố do thay đổi cấu hình được khôi phục trong bao lâu? |
| Policy violations | Có bao nhiêu thay đổi bị chặn vì IAM, network, encryption hoặc retention? |
| Mức độ tái hiện | Có truy ra commit, module/provider version, artifact digest, run ID và cấu hình cuối không? |
| Data SLI/SLO sau deploy | Freshness, timeliness, data quality và tỉ lệ pipeline thành công thay đổi thế nào? |

Định nghĩa chỉ số, cửa sổ quan sát và cách phân loại sự cố cần thống nhất trước khi đặt mục tiêu. Việc IaC apply đạt **không đồng nghĩa** dữ liệu đã sẵn sàng đúng kỳ hoặc đúng hợp đồng.

## 10. Tình huống end-to-end: thay đổi hạ tầng cho pipeline đơn hàng

Giả sử nền tảng có các thành phần:

| Thành phần | Trạng thái hiện tại | Phân loại |
|---|---|---|
| `bronze.orders_raw` | Bucket chứa sự kiện gốc và thông tin định danh khách hàng, bật mã hóa, chỉ identity ingestion/transform đọc theo quyền | Restricted |
| `spark-orders-stream` | Job Spark Structured Streaming đọc sự kiện, lưu checkpoint `checkpoints/orders/v1/`, ghi Silver | Workload production có trạng thái |
| `silver.orders` | Bảng chuẩn hóa theo contract v1, dùng cho mô hình dbt | Confidential |
| `dbt-orders` | Tạo `gold.fct_orders` trước 08:00 mỗi ngày | Workload phục vụ chỉ tiêu |
| `orders-dashboard` | Đọc Gold và cảnh báo nếu chưa có dữ liệu đúng kỳ | Consumer downstream |

Nhóm Data Platform đề xuất thay đổi đồng thời:

1. Tăng `spark.sql.shuffle.partitions` từ **120** lên **240** nhằm cải thiện xử lý một khối lượng dữ liệu lớn hơn.
2. Thay `checkpoint_location` của stream từ `checkpoints/orders/v1/` sang `checkpoints/orders/v2/` để “dễ nhận biết phiên bản”.
3. Nâng quyền của role `svc_dbt_orders_prod` từ đọc Silver lên cả đọc Bronze để hỗ trợ debug.
4. Rút thời gian retention của raw từ **90 ngày** xuống **7 ngày** để giảm chi phí.

**Phân tích thay đổi:**

| Đề xuất | Mức rủi ro | Hành động được khuyến nghị trước deploy |
|---|---|---|
| Tăng shuffle partitions | Cần đo hiệu năng và tính tương thích trạng thái nếu liên quan stream | Benchmark/soak test, theo dõi throughput, latency, chi phí; không giả định luôn nhanh hơn. |
| Đổi checkpoint path | **Cao** đối với query stateful | Không đổi chỉ để đặt tên. Xác định cách resume, state schema và sink idempotency, có phương án replay/migration nếu thật sự cần. |
| Mở quyền Bronze cho dbt | **Cao** về bảo mật | Từ chối mở rộng mặc định; dùng dữ liệu debug đã kiểm soát hoặc identity/job riêng có phê duyệt và thời hạn. |
| Rút retention raw | **Cao** về khả năng khôi phục và tuân thủ | Xác minh nghĩa vụ lưu giữ, cửa sổ replay/backfill, backup và chấp thuận từ data owner/Governance. |

Vì cả bốn thay đổi chạm nhiều ranh giới, **không nên gộp thành một lần apply để đánh giá hiệu năng**. Có thể tách thay đổi shuffle để đo trên staging, còn ba thay đổi nhạy cảm cần đánh giá riêng. Trạng thái “plan thành công” không phải lý do phê duyệt các đề xuất còn lại.

### 10.1. Kế hoạch triển khai được kiểm soát

1. Tách PR theo nhóm rủi ro và owner. Ghi baseline throughput, latency, chi phí, số lượng bản ghi, trạng thái checkpoint và freshness hiện tại.
2. Với shuffle partitions, chạy staging có khối lượng và phân phối dữ liệu đại diện; xác nhận job có thể khởi động/khôi phục và kết quả đầu ra không đổi.
3. Review Terraform plan để phát hiện mọi thay đổi ngoài dự kiến ở cluster, bucket, IAM và KMS. Chạy policy checks và xác minh đúng môi trường.
4. Triển khai artifact/cấu hình đã kiểm thử trong cửa sổ có giám sát, theo dõi `silver.orders` và `gold.fct_orders` theo đúng data interval.
5. Nếu latency hoặc lỗi tăng, khôi phục cấu hình compute về mức cũ theo runbook; đối chiếu đầu ra sau restart.
6. Riêng checkpoint, quyền đọc Bronze và retention: chỉ xây kế hoạch khác khi có yêu cầu nghiệp vụ rõ, kiểm thử điều kiện và người phê duyệt phù hợp.

## 11. Bài thực hành: thiết kế CI/CD cho IaC và cấu hình

Bạn phụ trách việc đưa quản lý cấu hình của một pipeline batch lên quy trình DataOps:

- Job `orders_batch` đọc file raw, chuẩn hóa bằng Spark và ghi `silver.orders`.
- Project dbt đọc Silver, ghi `gold.fct_orders`. Gold phải sẵn sàng **trước hoặc đúng 08:00** mỗi ngày theo giờ `Asia/Ho_Chi_Minh`.
- Dev và staging dùng dữ liệu synthetic; production chứa thông tin khách hàng phân loại Confidential.
- Repository có thư mục `infra/modules`, `infra/environments`, `config/pipelines` và `pipelines`.
- Một PR thay hai mục: **tăng Spark executor memory từ 4 GiB lên 8 GiB** và **đổi schema đích dbt từ `gold` thành `analytics_gold`**.
- Người quản lý nền tảng muốn biết kế hoạch có chấp nhận cả hai thay đổi cùng lúc hay không.

**Yêu cầu:**

1. Chỉ ra hai loại thay đổi tương ứng (compute configuration và data publishing contract), owner có quyền quyết định, test tối thiểu và điều kiện phê duyệt.
2. Vẽ pipeline PR → validate → plan → policy check → staging → production approval → apply → verify. Đánh dấu vị trí giữ plan artifact an toàn, khóa state và ghi audit.
3. Viết ít nhất **sáu kiểm tra** gồm cú pháp, security, quyền, data contract, kiểm thử job trên dữ liệu và kiểm tra consumer.
4. Thiết kế cách lưu `environment`, `spark.executor.memory`, `dbt target`, endpoint/secret reference để cùng artifact được promote và secrets không xuất hiện trong Git.
5. Đề xuất hai cách xuất bản sang `analytics_gold` mà dashboard đang đọc `gold.fct_orders` vẫn tiếp tục hoạt động trong thời gian migration.
6. Xây runbook khi apply thành công nhưng data mart chưa có dữ liệu trước 08:00: kiểm tra gì, ai chịu trách nhiệm, khi nào rollback hoặc roll-forward, làm sao đối soát dữ liệu?

### Gợi ý tự đối chiếu

- Tăng memory thường là thay đổi hiệu năng/cost nhưng cần test đủ tài nguyên, quota, chi phí và thời gian chạy. Nó không mặc nhiên yêu cầu data contract mới nếu kết quả dữ liệu không đổi.
- Đổi schema đích ảnh hưởng tên tài sản mà consumer đọc, grant, lineage, catalog, chính sách bảo mật và giao diện BI. Đó có thể là **breaking change**, cần kế hoạch chuyển đổi riêng dù chỉ sửa một dòng cấu hình.
- Có thể duy trì view tương thích ở `gold.fct_orders` trỏ tới bảng mới với kiểm soát ngữ nghĩa/quyền, hoặc chạy song song cả hai giao diện trong thời gian xác định. Chỉ loại bỏ cũ sau khi consumer đã chuyển và đối soát đạt.
- State backend production cần khóa và quyền riêng; PR không được sở hữu credential apply production. Phải đối chiếu plan với commit/state của lần triển khai được duyệt.
- Sau apply, kiểm thử cả khả năng chạy job, số lượng bản ghi, tính duy nhất, đúng schema/kỳ dữ liệu, freshness, timeliness và quyền BI. Apply “xanh” chưa đủ để công bố thành công.
- Rollback cấu hình compute thường dễ hơn việc phục hồi dữ liệu và các liên kết downstream sau khi đổi schema. Cần runbook đúng loại thay đổi.

## 12. Checklist trước mỗi thay đổi IaC/cấu hình

- [ ] Có yêu cầu thay đổi, mục tiêu, owner, môi trường, tài nguyên và data products bị ảnh hưởng.
- [ ] Thay đổi nằm trong Git, có phiên bản module/provider, source artifact và cấu hình cuối có thể tái hiện.
- [ ] State backend được bảo vệ, có locking/chống ghi đồng thời và kế hoạch backup/recovery phù hợp.
- [ ] Plan được review đúng môi trường và commit; đã phân loại thao tác create/update/replace/destroy cùng tác động chi phí và quyền.
- [ ] Có kiểm tra format, validate, secret scan, policy-as-code, IAM/network, kiểm thử pipeline và contract cần thiết.
- [ ] Cấu hình runtime được kiểm tra kiểu/phạm vi, có quy tắc merge và không chứa secret thật.
- [ ] Staging hoặc canary đã kiểm chứng hành vi có ý nghĩa, nhất là Spark stateful, dbt schema và orchestration schedule.
- [ ] Các thay đổi có nguy cơ xóa/ghi đè dữ liệu, đổi checkpoint, retention hay quyền nhạy cảm được duyệt riêng.
- [ ] Có chiến lược rollback/roll-forward và quy trình phục hồi dữ liệu; backup/snapshot khả dụng khi cần.
- [ ] Sau deploy đã xác nhận trạng thái hạ tầng lẫn dữ liệu, data quality, SLO, lineage, quyền và consumer.
- [ ] Audit ghi được commit, kế hoạch phê duyệt, người duyệt, service identity apply, thời điểm, kết quả và incident nếu có.

**Điểm cần nhớ:** IaC giúp hạ tầng có thể xem lại, kiểm soát và tái hiện; quy trình CI/CD giúp thay đổi được kiểm thử và phê duyệt trước khi áp dụng. Đối với Data Engineering, một thay đổi chỉ thực sự hoàn tất khi **tài nguyên đúng trạng thái, dữ liệu vẫn đúng nghĩa và đúng kỳ, quyền truy cập còn phù hợp, consumer còn hoạt động và có bằng chứng để khôi phục khi có sự cố**.
