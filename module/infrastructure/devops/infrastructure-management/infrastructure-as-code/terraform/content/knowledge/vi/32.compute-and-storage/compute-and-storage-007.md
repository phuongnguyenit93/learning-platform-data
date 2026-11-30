# Quản lý cấu hình dịch vụ dữ liệu mà không đưa dữ liệu nghiệp vụ vào state

Tài nguyên dữ liệu như database, object storage và message broker có hai nhóm nội dung khác nhau: cấu hình hạ tầng và dữ liệu nghiệp vụ. Terraform phù hợp để quản lý phần hạ tầng cùng metadata vận hành có vòng đời khai báo rõ ràng. Dữ liệu khách hàng, giao dịch, hồ sơ, event và nội dung file cần được xử lý bởi ứng dụng, công cụ migration hoặc pipeline dữ liệu chuyên dụng.

Ranh giới này quan trọng vì Terraform state lưu thông tin mà provider cần để theo dõi tài nguyên. State có thể chứa nhiều giá trị cấu hình và giá trị đọc từ API, kể cả giá trị được đánh dấu `sensitive`. Nếu dùng Terraform để đọc hoặc ghi dữ liệu nghiệp vụ, nội dung đó có thể bị sao chép vào state, plan, log hoặc artifact. Thiết kế an toàn là để Terraform quản lý dịch vụ dữ liệu và chỉ công bố metadata cần thiết; ứng dụng và hệ thống dữ liệu quản lý nội dung nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt cấu hình hạ tầng dữ liệu với dữ liệu nghiệp vụ được lưu bên trong dịch vụ.
- Giải thích vì sao Terraform state có thể lưu cả input values và provider-returned attributes.
- Hiểu `sensitive` chỉ kiểm soát hiển thị, không loại bỏ giá trị khỏi state hoặc plan.
- Chọn các thuộc tính database/storage/broker phù hợp để quản lý bằng Terraform.
- Tách schema migration, data migration và business data processing khỏi vòng đời hạ tầng.
- Thiết kế secret reference và dynamic credentials để tránh đưa secret value vào state.
- Nhận diện rủi ro khi dùng data source để đọc secret hoặc dữ liệu ứng dụng.
- Dùng outputs chỉ để công bố endpoint, ID và metadata cần thiết.
- Hiểu giới hạn của ephemeral values và write-only arguments khi provider hỗ trợ.
- Tổ chức CI/CD tách biệt infrastructure provisioning, database migration và application deployment.

## 2. Phân biệt cấu hình dịch vụ với dữ liệu nghiệp vụ

### 2.1. Cấu hình hạ tầng là gì?

Đây là các thuộc tính quyết định dịch vụ được tạo và vận hành như thế nào, ví dụ:

- Database engine, engine version, instance class và storage type.
- VPC, subnet group, security groups và private connectivity.
- Encryption at rest, KMS key, TLS requirements và network exposure.
- Backup retention, maintenance window, high availability và deletion protection.
- Parameter group, option group, logging và monitoring settings.
- Bucket policy, lifecycle policy, versioning và replication configuration.
- Queue/broker size, retention policy, encryption và access policy.
- Resource identifiers, endpoint, port, ARN và metadata cần cho consumer.

Các thuộc tính này thường có vòng đời hạ tầng rõ ràng, có thể review bằng plan và được quản lý theo desired state.

### 2.2. Dữ liệu nghiệp vụ là gì?

Dữ liệu nghiệp vụ là nội dung mà ứng dụng lưu trữ hoặc xử lý trong dịch vụ:

- Hồ sơ khách hàng, thông tin định danh và thông tin liên hệ.
- Đơn hàng, thanh toán, số dư, giao dịch và lịch sử hoạt động.
- Nội dung file, ảnh, tài liệu và object payload.
- Event, message, job payload và dữ liệu telemetry có chứa thông tin người dùng.
- Bản ghi nghiệp vụ, bảng dữ liệu và nội dung do người dùng tạo.
- Nội dung backup, export hoặc snapshot chứa dữ liệu thật.

Những dữ liệu này cần được xử lý bởi ứng dụng, database migration tool, data pipeline hoặc dịch vụ chuyên dụng có cơ chế kiểm soát dữ liệu phù hợp.

### 2.3. Dữ liệu metadata có thể được quản lý có chọn lọc

Không phải mọi thứ nằm trong database đều là business data. Một số metadata như database name, schema owner, role name hoặc migration version có thể cần được quản lý. Tuy nhiên, nếu provider resource lưu password, SQL text, query result hoặc nội dung record trong state, cần đánh giá kỹ trước khi đưa vào Terraform.

Quy tắc thực tế: Terraform có thể quản lý metadata và cấu hình có vòng đời hạ tầng; nội dung nghiệp vụ và thao tác trên dữ liệu cần thuộc hệ thống chuyên trách.

### 2.4. Bảng phân định trách nhiệm

| Thành phần | Ví dụ | Công cụ phù hợp |
|---|---|---|
| Hạ tầng database | Instance, subnet group, security group, storage | Terraform |
| Database service configuration | Parameter group, backup, encryption, maintenance | Terraform và provider resource |
| Schema migration | Tạo/đổi table, index, constraint | Flyway, Liquibase, Atlas, Sqitch hoặc migration framework của ứng dụng |
| Business records | Customer, order, payment, event payload | Ứng dụng và data service |
| Data transformation | ETL, backfill, deduplication, aggregation | Data pipeline hoặc batch job |
| Secret value | Password, token, private key | Secret manager/Vault và runtime identity |
| Service metadata | Endpoint, resource ID, secret ARN/reference | Terraform output hoặc configuration registry |

## 3. Vì sao Terraform state có thể chứa dữ liệu?

### 3.1. State lưu nhiều hơn resource ID

Terraform state duy trì binding giữa resource address và remote object, đồng thời lưu các thuộc tính cần thiết để lập kế hoạch và quản lý tài nguyên. Tùy resource/provider, state có thể chứa:

- Các argument đã cấu hình.
- Thuộc tính provider đọc được từ API.
- Computed attributes và metadata.
- Giá trị input đã được gán vào các thuộc tính resource.
- Kết quả của data sources.
- Output values của root module.

Vì vậy, state không phải chỉ là danh sách ID. Một resource quản lý nội dung có thể khiến nội dung đó được lưu trong state.

### 3.2. Sensitive không có nghĩa là không lưu

```hcl
variable "database_password" {
  type      = string
  sensitive = true
}

resource "example_database_user" "application" {
  username = "orders_app"
  password = var.database_password
}
```

`sensitive = true` giúp Terraform che giá trị trong nhiều CLI/UI outputs. Nếu provider resource nhận password như một argument thông thường và lưu nó trong state, giá trị vẫn có thể nằm trong state snapshot và saved plan.

Không dùng sensitive flag như một cách thay thế cho việc loại secret khỏi state. Trước khi dùng resource quản lý credential, kiểm tra provider documentation và schema để biết giá trị nào được lưu, giá trị nào được redacted và có hỗ trợ write-only hay không.

### 3.3. Data source cũng có thể ghi kết quả vào state

Data source đọc dữ liệu từ provider trong quá trình plan/apply. Các thuộc tính được đọc có thể được ghi vào state để Terraform sử dụng ở các lần chạy sau.

Do đó, truy vấn secret value, customer records hoặc dữ liệu nghiệp vụ bằng data source có thể đưa dữ liệu đó vào state. Đổi từ resource sang data source không tự giải quyết rủi ro lưu trữ.

### 3.4. Plan và log cũng là nơi có thể lộ dữ liệu

Saved plan, plan JSON, debug logs, CI artifacts và output từ `terraform show` có thể chứa giá trị nhạy cảm. Một số lệnh che giá trị trong terminal, nhưng file hoặc cấu trúc JSON có thể giữ nhiều thông tin hơn.

Không commit state, backup state, plan file hoặc JSON output vào Git. Giới hạn quyền tải artifact, retention, log access và quy trình debug.

## 4. Ranh giới kiến trúc: Terraform, migration và ứng dụng

### 4.1. Terraform quản lý lớp dịch vụ

Terraform tạo và cấu hình database service, network, encryption, backup, parameter group, monitoring và quyền truy cập. Những thay đổi này thường có thể được review trước bằng plan.

### 4.2. Migration tool quản lý schema

Schema migration tạo hoặc thay đổi cấu trúc database như table, index, constraint, stored procedure và version metadata. Công cụ migration thường có migration history và cơ chế kiểm soát thứ tự/transaction riêng.

Chạy migration sau khi database sẵn sàng và credentials được cấp qua secret manager. Không dùng Terraform provisioner để chạy chuỗi SQL migration như một side effect của resource creation.

### 4.3. Ứng dụng quản lý business records

Ứng dụng hoặc data pipeline chịu trách nhiệm đọc/ghi records, xử lý transaction, validation, retention và quyền truy cập dữ liệu. Terraform không nên import/export bảng dữ liệu hoặc lưu record vào local state.

### 4.4. Sơ đồ trách nhiệm

```text
Terraform configuration
        |
        v
Database service / storage / network / encryption
        |
        +----> Endpoint + resource ID + secret reference
                         |
                         v
                Application deployment
                         |
                         v
                 Runtime secret retrieval
                         |
                         v
                 Schema migration tool
                         |
                         v
                  Business data operations
```

Terraform cung cấp dịch vụ và metadata kết nối. Runtime identity lấy secret khi cần. Migration tool quản lý schema; ứng dụng quản lý dữ liệu nghiệp vụ.

## 5. Quản lý database service bằng Terraform

### 5.1. Các thuộc tính thường phù hợp

Với managed database, Terraform thường quản lý:

- Engine, version và instance class.
- Storage allocation, storage type và autoscaling limit.
- Subnet group, security group và network exposure.
- Encryption key, backup retention và maintenance window.
- Multi-AZ/high availability và deletion protection.
- Parameter group và logging settings.
- Tags, monitoring và service identifiers.

Không cần Terraform quản lý các record của ứng dụng để đạt được khả năng tái tạo hạ tầng.

### 5.2. Ví dụ tạo RDS PostgreSQL với password do dịch vụ quản lý

Ví dụ sau dùng khả năng quản lý master password của Amazon RDS. Terraform quản lý database instance và yêu cầu dịch vụ quản lý secret; password value không được truyền trực tiếp trong HCL.

```hcl
variable "postgres_engine_version" {
  type = string
}

variable "db_instance_class" {
  type = string
}

variable "database_kms_key_arn" {
  type = string
}

variable "database_subnet_group_name" {
  type = string
}

variable "database_security_group_id" {
  type = string
}

resource "aws_db_instance" "orders" {
  identifier             = "orders-prod"
  engine                 = "postgres"
  engine_version         = var.postgres_engine_version
  instance_class         = var.db_instance_class
  allocated_storage      = 100
  storage_type           = "gp3"
  storage_encrypted      = true
  kms_key_id             = var.database_kms_key_arn
  db_name                = "orders"
  username               = "orders_admin"
  manage_master_user_password = true
  db_subnet_group_name   = var.database_subnet_group_name
  vpc_security_group_ids = [var.database_security_group_id]
  parameter_group_name   = aws_db_parameter_group.orders.name
  backup_retention_period = 14
  multi_az               = true
  deletion_protection    = true
  apply_immediately      = false

  lifecycle {
    prevent_destroy = true
  }

  tags = {
    Service     = "orders"
    Environment = "prod"
    ManagedBy   = "Terraform"
  }
}
```

Trong ví dụ, `manage_master_user_password` yêu cầu RDS quản lý master password trong AWS Secrets Manager. Kiểm tra engine/version/region/provider support và quyền IAM cần thiết trước khi sử dụng. Terraform không cần đọc secret value để tạo database.

`prevent_destroy` là guardrail ở Terraform configuration; nó không thay thế deletion protection của dịch vụ hoặc backup/restore policy. Các giá trị storage, class, version và retention cần được chọn theo workload thực tế.

### 5.3. Công bố endpoint và port

Root module có thể công bố metadata không phải secret mà consumer cần:

```hcl
output "database_endpoint" {
  description = "Endpoint của database orders"
  value       = aws_db_instance.orders.address
}

output "database_port" {
  description = "Port kết nối database orders"
  value       = aws_db_instance.orders.port
}

output "database_resource_id" {
  description = "Resource ID của database orders"
  value       = aws_db_instance.orders.resource_id
}
```

Endpoint và resource ID vẫn có thể là thông tin nội bộ. Chỉ chia sẻ cho consumer được phép; không đưa ra output công khai hoặc log không kiểm soát.

### 5.4. Quản lý parameter group

Parameter group là cấu hình dịch vụ, có thể phù hợp để quản lý bằng Terraform:

```hcl
resource "aws_db_parameter_group" "orders" {
  name   = "orders-postgres-parameters"
  family = "postgres16"

  parameter {
    name         = "log_min_duration_statement"
    value        = "1000"
    apply_method = "pending-reboot"
  }

  tags = {
    Service     = "orders"
    Environment = "prod"
  }
}
```

Family phải khớp engine major version được chọn. Trước khi thay đổi parameter, xem xét yêu cầu reboot, tác động hiệu năng và khả năng tương thích ứng dụng.

### 5.5. Cấu hình dịch vụ không phải nội dung dữ liệu

Parameter `log_min_duration_statement`, backup retention hoặc encryption là cấu hình vận hành. SQL insert/update customer records, import bảng giao dịch hoặc chạy backfill không phải cấu hình hạ tầng và cần được thực hiện bởi migration/data pipeline.

## 6. Không quản lý business data bằng Terraform resource

### 6.1. Tránh resource lưu payload

Một số provider có thể cung cấp resource để tạo record, object hoặc document trong dịch vụ. Nếu argument chứa business payload, Terraform có thể lưu giá trị đó trong state và plan.

Ví dụ không nên dùng Terraform để tạo từng customer record, order row hoặc document payload chỉ vì provider có resource tương ứng. Vòng đời của business records thường không đồng bộ với vòng đời infrastructure và cần transaction/validation của ứng dụng.

### 6.2. Không dùng Terraform để import/export dữ liệu nghiệp vụ

`terraform import` gắn một remote infrastructure object vào state; nó không phải công cụ import dữ liệu bảng hoặc file nghiệp vụ.

Không dùng `local_file`, `templatefile`, `external` data source hoặc provisioner để đọc dump database, export customer records hay ghi payload vào state. Các kết quả và file trung gian có thể bị lưu trong workspace, plan, log hoặc artifact.

### 6.3. Không truy vấn dữ liệu ứng dụng bằng data source

Không viết data source để lấy danh sách khách hàng, giao dịch, email, nội dung message hoặc dữ liệu cá nhân rồi dùng chúng làm input cho resource khác. Kết quả có thể được lưu trong state và tạo thêm bản sao dữ liệu.

Nếu Terraform cần biết một thuộc tính định danh của dịch vụ, đọc metadata tối thiểu như ARN, endpoint, version hoặc resource ID qua data source phù hợp.

### 6.4. Không đặt SQL migration trong provisioner

Provisioners như `local-exec` và `remote-exec` có thể tạo side effects khó dự đoán, phụ thuộc môi trường chạy và không có lifecycle semantics tốt cho schema/data migration.

Không dùng provisioner để dump/import dữ liệu, chạy migration script, tạo business users hàng loạt hoặc cập nhật records. Dùng pipeline migration riêng có version, transaction, approval và audit.

## 7. Quản lý schema và data migration bên ngoài Terraform

### 7.1. Schema migration

Schema migration thay đổi cấu trúc database theo version. Ví dụ:

- Tạo table hoặc index.
- Thêm/đổi column và constraint.
- Thay stored procedure hoặc view.
- Thêm index online/concurrently nếu engine hỗ trợ.
- Thực hiện expand/contract migration để ứng dụng cũ và mới cùng tương thích.

Các công cụ như Flyway, Liquibase, Atlas hoặc Sqitch quản lý migration files, checksums, history table và thứ tự chạy theo khả năng của từng công cụ.

### 7.2. Data migration

Backfill, deduplication, re-encryption hoặc chuyển dữ liệu giữa schema cần job/pipeline riêng. Thiết kế theo batch, checkpoint, retry, idempotency và khả năng rollback/forward-fix.

Không nhúng dataset vào Terraform variable hoặc state để truyền dữ liệu giữa môi trường.

### 7.3. Thứ tự triển khai

Một quy trình thường gồm:

1. Terraform provision hoặc cập nhật database infrastructure.
2. Xác minh endpoint, network, encryption, backup và monitoring.
3. Cấp runtime identity và quyền truy cập secret.
4. Chạy schema migration trong pipeline có kiểm soát.
5. Deploy application tương thích với schema mới.
6. Chạy backfill hoặc data migration nếu cần.
7. Kiểm tra health, query behavior và data integrity.
8. Thu hồi quyền migration tạm thời nếu không còn cần.

Với thay đổi cần backward compatibility, có thể triển khai theo expand/contract: thêm schema mới, deploy code hỗ trợ cả hai, backfill, chuyển đọc/ghi, rồi mới loại bỏ schema cũ.

### 7.4. Ownership và rollback

Infrastructure team sở hữu service configuration và lifecycle. Database/application team sở hữu schema migration và business data semantics. Xác định ai được chạy migration, ai phê duyệt destructive changes và ai phục hồi backup.

Terraform destroy hoặc recreate database không phải rollback migration. Backup/point-in-time recovery, schema rollback và application rollback là các quy trình riêng.

## 8. Secret values và secret references

### 8.1. Phân biệt value với reference

Secret value là password/token/private key thực tế. Secret reference là ARN, resource ID hoặc path cho phép workload lấy secret theo quyền riêng.

Terraform thường chỉ cần quản lý reference hoặc bật tính năng secret management của dịch vụ. Ứng dụng lấy value khi chạy bằng identity được cấp quyền.

### 8.2. Tránh truyền secret value qua Terraform

Không đưa secret value vào:

- HCL literal hoặc `.tfvars` được commit.
- `-var` trong command line hoặc shell history.
- `random_password` nếu mục tiêu là giữ password hoàn toàn ngoài state.
- `aws_secretsmanager_secret_version.secret_string` nếu provider lưu secret string trong state.
- `data.aws_secretsmanager_secret_version.secret_string` để đọc secret value vào cấu hình.
- Root outputs, `terraform_remote_state` hoặc pipeline artifacts.

`random_password` có thể tạo password tốt về mặt ngẫu nhiên, nhưng resource value được lưu trong Terraform state. Secret manager cần là nơi lưu giữ và phân phối secret thực tế.

### 8.3. Dùng managed secret

Với dịch vụ hỗ trợ tự quản lý master password, bật tính năng đó để dịch vụ tạo, lưu và rotation secret theo khả năng. Terraform quản lý cấu hình dịch vụ và metadata secret reference, không đọc password.

### 8.4. Dùng dynamic credentials

Khi nền tảng hỗ trợ, workload có thể nhận credentials ngắn hạn qua IAM authentication, workload identity hoặc Vault dynamic secrets. Credentials có thời hạn và được cấp theo identity, giảm nhu cầu lưu password tĩnh.

Terraform có thể tạo IAM role/policy hoặc cấu hình trust relationship. Runtime workload dùng identity để lấy token/credential; Terraform không cần giữ credential đó trong state.

### 8.5. Không đọc secret chỉ để đánh dấu sensitive

Ví dụ, dùng data source đọc `SecretString`, sau đó đánh dấu output sensitive, vẫn có thể đưa giá trị vào state. Nếu chỉ cần ARN, đọc metadata secret thay vì secret version/value.

### 8.6. Rotation

Secret rotation cần phối hợp với connection pool và ứng dụng. Nếu password đổi, ứng dụng phải lấy phiên bản mới hoặc làm mới connection theo cách an toàn.

Không đưa password đã rotate trở lại Terraform input rồi apply chỉ để đồng bộ state. Dùng secret manager và runtime retrieval làm nguồn chuẩn cho secret value.

## 9. Ephemeral values và write-only arguments

### 9.1. Ý nghĩa

Các phiên bản Terraform mới có cơ chế ephemeral values và một số provider resource có write-only arguments. Mục tiêu là cho phép truyền dữ liệu tạm thời trong các ngữ cảnh được hỗ trợ mà không lưu giá trị đó như thuộc tính thông thường trong state/plan.

### 9.2. Không phải mọi resource đều hỗ trợ

Khả năng dùng ephemeral value phụ thuộc loại expression, resource/provider schema và phiên bản Terraform. Write-only argument phải được provider triển khai rõ ràng; không thể tự đánh dấu một argument thông thường thành write-only bằng `sensitive = true`.

### 9.3. Kiểm tra compatibility

Trước khi dùng:

- Xác nhận Terraform CLI version hỗ trợ tính năng.
- Kiểm tra provider version và resource schema có write-only argument tương ứng.
- Xác minh giá trị không bị ghi vào state bởi một resource/data source khác.
- Kiểm tra plan/log behavior và các giới hạn ngữ cảnh ephemeral.
- Có test chứng minh secret không xuất hiện trong state/plan artifact.

### 9.4. Vẫn cần secret manager

Ephemeral/write-only giảm một số rủi ro lưu trữ trong Terraform, nhưng không thay thế secret manager, IAM, TLS, audit hoặc kiểm soát runtime. Giá trị vẫn có thể lộ qua shell, process environment, provider logs hoặc hệ thống nhận dữ liệu nếu thiết kế không an toàn.

## 10. Data sources: chỉ đọc metadata cần thiết

### 10.1. Data source phù hợp

Có thể dùng data source để lấy metadata hạ tầng như:

- ARN hoặc ID của KMS key được phê duyệt.
- VPC/subnet ID do platform team sở hữu.
- Secret ARN hoặc secret metadata, không lấy secret value.
- AMI ID hoặc service endpoint.
- Account ID và region hiện tại.

### 10.2. Data source không phải kênh truy vấn business data

Không dùng data source để truy vấn row, message payload, customer list hoặc nội dung object. Kết quả data source có thể được ghi vào state và được lưu lâu hơn vòng đời của lần truy vấn.

### 10.3. External data source cũng cần thận trọng

`external` data source chạy chương trình bên ngoài và nhận JSON output. Output được Terraform sử dụng như data source result và có thể được lưu trong state. Không dùng external data source để trả secret hoặc business data.

Chương trình external cũng có thể chạy trong môi trường CI với quyền cao. Kiểm soát executable, inputs, environment variables, logs và nguồn code như một phần của supply chain.

## 11. Outputs và chia sẻ dữ liệu giữa root modules

### 11.1. Công bố metadata tối thiểu

Root outputs có thể cung cấp endpoint, port, resource ID, ARN hoặc secret reference mà consumer cần. Không output password, customer records hoặc database query results.

### 11.2. `sensitive` không bảo vệ remote state

Đánh dấu output sensitive giúp che giá trị trong một số giao diện, nhưng value vẫn có thể nằm trong state snapshot. Người có quyền đọc state có thể lấy nhiều dữ liệu hơn output consumer nhìn thấy.

### 11.3. Chọn kênh công bố

| Giá trị cần chia sẻ | Kênh phù hợp |
|---|---|
| Database endpoint/port | Output hoặc configuration registry có kiểm soát |
| Database resource ID/ARN | Output hoặc service registry |
| Secret ARN/path | Output metadata hoặc registry; value đọc từ secret manager |
| Password/token/private key | Secret manager/Vault với runtime identity |
| Business records | API/application/data pipeline |
| Schema migration version | Migration history table hoặc release metadata |

Khi dùng `terraform_remote_state`, đánh giá rằng quyền đọc backend có thể cho phép đọc toàn bộ state snapshot. Nếu consumer chỉ cần một endpoint, Parameter Store hoặc registry với quyền theo path có thể phù hợp hơn.

## 12. Bảo vệ state, plan và môi trường thực thi

### 12.1. Remote backend

Dùng backend remote được quản trị với encryption at rest, TLS, access control, locking và versioning/backup. Không chia sẻ local state qua Git, chat hoặc thư mục công khai.

### 12.2. Least privilege

Tách quyền backend và provider:

- Plan job chỉ có quyền đọc state và provider read permissions cần thiết, cùng quyền lock nếu backend yêu cầu.
- Apply job có quyền ghi state và provider permissions để thực hiện thay đổi đã phê duyệt.
- Migration job có database permissions riêng, không cần quyền ghi Terraform state.
- Application runtime chỉ có quyền đọc secret và truy cập database theo nhiệm vụ.

### 12.3. Artifact và log

Không commit state, plan, `terraform show -json`, database dump hoặc migration output vào repository. Giới hạn quyền tải artifact, retention, log access và debug verbosity.

### 12.4. Không in dữ liệu nhạy cảm

Tránh `terraform output -json` toàn bộ hoặc dump state để debug trong CI. Nếu cần kiểm tra, chọn đúng metadata không nhạy cảm và mask các giá trị có thể lộ secret.

### 12.5. Backup và restore

Backup database chứa business data phải tuân theo retention, encryption, residency và access policy của dữ liệu. Terraform state backup là một loại artifact khác và cũng cần bảo vệ.

Không coi state backup là database backup. Restore database khôi phục nội dung dữ liệu; restore Terraform state khôi phục metadata quản lý hạ tầng. Hai quy trình có mục tiêu và tác động khác nhau.

## 13. CI/CD tách biệt infrastructure và data lifecycle

### 13.1. Infrastructure pipeline

Pipeline Terraform nên tập trung vào:

- Format, validate, test và plan.
- Review thay đổi database instance, network, storage, encryption và backup.
- Policy checks cho security, availability và tagging.
- Apply theo approval và protected identity.
- Công bố endpoint/ID/secret reference không nhạy cảm.

### 13.2. Database migration pipeline

Pipeline migration nên:

- Dùng migration files được version hóa.
- Lấy database credentials qua secret manager hoặc dynamic identity.
- Xác minh database readiness và backup/restore strategy.
- Chạy migration với quyền database tối thiểu.
- Ghi migration version và kết quả.
- Có retry/rollback hoặc forward-fix plan phù hợp.

### 13.3. Application pipeline

Ứng dụng nhận endpoint và secret reference từ deployment configuration. Runtime identity lấy secret value khi cần, sau đó kết nối database và xử lý business records.

Không chuyển secret value qua Terraform output hoặc build artifact. Không cần chạy Terraform mỗi khi có một giao dịch hoặc batch dữ liệu nghiệp vụ mới.

### 13.4. Thứ tự và tương thích

Infrastructure pipeline có thể chạy trước migration; migration chạy trước hoặc theo giai đoạn tương thích với application release. Với schema breaking change, dùng expand/contract và rollout có giám sát.

Định nghĩa dependency và approval giữa pipeline nhưng giữ quyền sở hữu riêng: Terraform không trở thành công cụ transaction dữ liệu chỉ vì nó khởi tạo database.

## 14. Những lỗi thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
|---|---|---|
| Lưu business records bằng Terraform resource | Nội dung có thể đi vào state/plan và khó quản lý lifecycle | Dùng application/API/data pipeline |
| Đọc secret bằng data source rồi đánh dấu sensitive | Secret value vẫn có thể nằm trong state | Chỉ đọc secret reference; runtime lấy value |
| Dùng `random_password` rồi lưu resource value | Password được giữ trong Terraform state | Dùng managed/dynamic secret mechanism |
| Đưa SQL migration vào provisioner | Side effect khó lặp lại, retry và rollback | Dùng migration tool/pipeline riêng |
| Dùng `terraform import` để import bảng dữ liệu | Nhầm resource import với business data import | Dùng database/data migration tooling |
| Cho rằng `sensitive` mã hóa state | Giá trị vẫn tồn tại trong state/plan | Backend encryption và access control |
| Dùng `external` data source trả customer data | Result có thể được ghi vào state | Gọi API trong ứng dụng/data job |
| Output database password | Secret lan sang state và consumer | Output secret ARN/path thay cho value |
| Cấp quyền database admin cho app runtime | Tăng blast radius khi ứng dụng bị xâm nhập | Role/schema permissions tối thiểu |
| Trộn database backup với state backup | Khôi phục sai loại dữ liệu | Tách runbook và retention |

## 15. Quy trình review cấu hình dịch vụ dữ liệu

1. Xác định resource là infrastructure metadata, service configuration, secret hay business data.
2. Liệt kê những thuộc tính provider sẽ ghi vào state và plan.
3. Loại business records, payload, dump và query results khỏi Terraform inputs/data sources.
4. Chọn resource quản lý database/storage/network/backup/encryption phù hợp.
5. Dùng managed secret hoặc dynamic credentials; không truyền secret value nếu không cần.
6. Công bố endpoint, ID và secret reference tối thiểu.
7. Kiểm tra output, data source và remote state không làm lộ dữ liệu.
8. Review plan cho replacement, destroy, storage changes, encryption và backup behavior.
9. Chạy schema/data migration bằng pipeline chuyên trách.
10. Xác minh runtime identity, connectivity, secret rotation và data integrity.
11. Bảo vệ state, plan, logs, backups và artifacts.
12. Ghi rõ owner và runbook cho infrastructure, migration và business data.

## 16. Checklist review

- [ ] Terraform chỉ quản lý hạ tầng và service metadata có vòng đời khai báo rõ.
- [ ] Không có customer records, transaction rows, message payload hoặc file content trong HCL inputs.
- [ ] Không dùng data source/external provider để đọc business data.
- [ ] Hiểu resource/provider attributes nào được ghi vào state.
- [ ] Không coi `sensitive` là cơ chế loại bỏ hoặc mã hóa giá trị trong state.
- [ ] Database encryption, network, backup, retention và deletion protection được review.
- [ ] Schema migration chạy qua công cụ/pipeline riêng.
- [ ] Data backfill và business data transformation chạy ngoài Terraform.
- [ ] Secret value được giữ trong secret manager/Vault.
- [ ] Runtime dùng identity tối thiểu để lấy secret và kết nối dịch vụ.
- [ ] Outputs chỉ công bố endpoint, ID, ARN hoặc reference cần thiết.
- [ ] `terraform_remote_state` được đánh giá theo quyền đọc toàn state.
- [ ] Ephemeral/write-only chỉ dùng khi CLI và provider hỗ trợ rõ ràng.
- [ ] State backend có encryption, locking, versioning và access policy.
- [ ] Plan/state/log/artifacts không bị commit hoặc chia sẻ công khai.
- [ ] Database backup và Terraform state backup có runbook riêng.
- [ ] CI tách infrastructure apply, schema migration và application release.
- [ ] Có owner và audit trail cho từng lớp thay đổi.

## 17. Câu hỏi tự đánh giá

1. Cấu hình database khác business data như thế nào?
2. Vì sao Terraform state có thể chứa giá trị ngoài resource ID?
3. `sensitive = true` bảo vệ điều gì và không bảo vệ điều gì?
4. Vì sao data source có thể đưa secret hoặc business data vào state?
5. Thuộc tính database nào thường phù hợp để quản lý bằng Terraform?
6. Vì sao không nên tạo customer records hoặc order rows bằng Terraform?
7. `terraform import` khác database data import như thế nào?
8. Vì sao schema migration nên chạy trong pipeline riêng?
9. Secret value khác secret reference ở điểm nào?
10. Vì sao không nên dùng `random_password` như một cách giữ secret ngoài state?
11. Ephemeral values và write-only arguments cần điều kiện hỗ trợ nào?
12. Làm thế nào chia sẻ database endpoint mà không chia sẻ password?
13. Vì sao database backup và Terraform state backup cần quy trình riêng?
14. CI nên tách infrastructure, migration và application deployment ra sao?

Người học sẵn sàng quản lý dịch vụ dữ liệu an toàn khi có thể dùng Terraform để tạo và cấu hình dịch vụ, giữ secret cùng business records trong hệ thống chuyên trách, tách schema/data migration khỏi state và chỉ công bố metadata cần thiết cho consumer.
