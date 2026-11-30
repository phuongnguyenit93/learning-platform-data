# Hiểu khóa state và điều kiện hỗ trợ của từng backend

Terraform state là dữ liệu dùng để ánh xạ địa chỉ resource trong cấu hình với đối tượng thực tế. Khi nhiều người hoặc nhiều pipeline cùng thao tác trên một state, hai tiến trình có thể đọc cùng trạng thái cũ rồi ghi các kết quả khác nhau, làm mất cập nhật hoặc khiến state không còn phản ánh đúng hạ tầng. State locking giải quyết rủi ro cạnh tranh này bằng cách cho phép một thao tác giữ khóa trong thời gian cần thiết và từ chối thao tác xung đột.

Khả năng khóa phụ thuộc backend đang lưu state. Backend local, S3, Azure Blob, Google Cloud Storage, Consul, HTTP và HCP Terraform có cơ chế cùng điều kiện cấu hình khác nhau. Hiểu sự khác biệt đó giúp chọn backend phù hợp, thiết lập quyền đúng và xử lý lock conflict an toàn trong quy trình quản lý hạ tầng bằng Terraform và HCL.

## 1. State locking giải quyết vấn đề gì?

Giả sử hai pipeline cùng quản lý một workspace. Pipeline A đọc state tại thời điểm T1 và chuẩn bị cập nhật resource. Pipeline B cũng đọc state cũ, thực hiện một thay đổi khác và ghi state trước. Nếu A tiếp tục ghi kết quả dựa trên state cũ, thông tin B vừa cập nhật có thể bị ghi đè hoặc hai kết quả không còn nhất quán.

State locking ngăn hai thao tác có khả năng xung đột cùng ghi một state tại một thời điểm. Một tiến trình lấy khóa trước; các tiến trình khác phải chờ, hoặc nhận lỗi khóa đang được giữ tùy lệnh và cấu hình timeout.

```mermaid
flowchart TD
    A[Pipeline A yêu cầu khóa] --> B{Backend cấp khóa?}
    B -->|Có| C[A đọc và thao tác state]
    B -->|Không, đang bị khóa| D[Pipeline B chờ hoặc nhận lỗi]
    C --> E[Ghi state nếu cần]
    E --> F[Giải phóng khóa]
    F --> G[Pipeline B có thể tiếp tục]
```

Locking đặc biệt quan trọng với `terraform apply`, các lệnh thay đổi state và các thao tác cần bảo đảm dữ liệu nhất quán trong môi trường dùng chung. Terraform tự động sử dụng locking khi backend hỗ trợ và lệnh cần khóa. Nếu không lấy được khóa, Terraform thường dừng thay vì tiếp tục ghi state trong điều kiện không an toàn.

## 2. Khóa state không phải là backup hoặc mã hóa

State locking chỉ điều phối quyền thao tác đồng thời. Nó không thay thế các biện pháp bảo vệ khác.

| Cơ chế | Mục đích | Không giải quyết |
|---|---|---|
| State locking | Ngăn các thao tác ghi state xung đột cùng lúc | Không khôi phục state bị xóa hoặc hỏng |
| Versioning/backup | Khôi phục phiên bản state trước đó | Không ngăn hai pipeline chạy đồng thời |
| Encryption | Bảo vệ nội dung state khi lưu trữ hoặc truyền tải | Không quyết định ai được phép ghi state |
| Access control | Giới hạn danh tính được đọc/ghi state | Không tự điều phối các thao tác đồng thời |
| Audit log | Ghi nhận ai truy cập hoặc thay đổi dữ liệu | Không tự ngăn thao tác sai |

Một backend production thường cần phối hợp locking, mã hóa, phân quyền tối thiểu, versioning/backup và audit. Một lock hoạt động tốt vẫn không ngăn người có quyền xóa state, sửa tài nguyên trực tiếp trên cloud hoặc đọc dữ liệu nhạy cảm.

## 3. Khi nào Terraform lấy và giải phóng khóa?

Terraform tự động khóa state trong những thao tác có khả năng ghi hoặc cần bảo đảm state không bị tiến trình khác thay đổi trong lúc xử lý. Các lệnh như `plan`, `apply`, `refresh-only` và những state operation có thể cần locking tùy backend và phiên bản Terraform. Các lệnh chỉ đọc có thể không cần giữ khóa ghi trong cùng khoảng thời gian.

Khi khóa được cấp, backend ghi nhận thông tin về lock để nhận diện tiến trình đang giữ khóa. Thông tin có thể gồm ID, thao tác, đường dẫn state, người thực hiện, phiên bản Terraform và thời điểm tạo. Sau khi thao tác kết thúc bình thường, Terraform giải phóng khóa.

Nếu tiến trình bị dừng đột ngột, máy chạy pipeline mất kết nối hoặc runner bị hủy, khóa có thể còn tồn tại cho tới khi backend xác định hoặc người vận hành xử lý. Không nên xóa lock ngay khi thấy lỗi; trước tiên phải xác định tiến trình đang giữ khóa còn hoạt động hay không.

## 4. Các tùy chọn liên quan đến locking

### Chờ khóa với `-lock-timeout`

Có thể yêu cầu Terraform chờ khóa trong một khoảng thời gian:

```bash
terraform plan -lock-timeout=5m
terraform apply -lock-timeout=5m
```

Nếu state đang được một pipeline khác sử dụng, lệnh có thể chờ cho tới khi khóa được giải phóng. Khi hết thời gian mà vẫn không lấy được khóa, lệnh thất bại. Timeout phù hợp giúp pipeline không lỗi ngay chỉ vì một thao tác ngắn đang chạy, nhưng cũng không khiến một lock bị treo tự động biến mất.

### Tắt locking bằng `-lock=false`

Một số lệnh có tùy chọn `-lock=false`:

```bash
terraform plan -lock=false
```

Tùy chọn này bỏ qua việc lấy khóa. Nếu một tiến trình khác đang ghi state, lệnh có thể đọc dữ liệu không nhất quán hoặc tạo ra kết quả dựa trên trạng thái đã thay đổi giữa chừng. Không dùng `-lock=false` để né lock conflict trong pipeline dùng chung. Chỉ cân nhắc trong tình huống đọc/điều tra đặc biệt khi đã đánh giá được rủi ro và bảo đảm không có thao tác ghi cạnh tranh.

## 5. Điều kiện hỗ trợ locking phụ thuộc backend

Không phải mọi backend đều triển khai locking theo cùng cách hoặc có cùng điều kiện. Cần xem tài liệu backend của đúng phiên bản Terraform đang dùng và cấu hình thực tế của tổ chức.

| Backend | Cơ chế khóa phổ biến | Điều kiện và lưu ý |
|---|---|---|
| `local` | Khóa file trên máy chạy Terraform | Phù hợp làm việc cục bộ; phối hợp giữa nhiều máy phụ thuộc hệ thống file dùng chung và không nên coi là cơ chế distributed lock cho nhóm |
| `s3` | S3 lockfile với `use_lockfile`; cấu hình cũ có thể dùng DynamoDB locking | Cần bật tính năng phù hợp phiên bản Terraform và cấp quyền đọc/ghi/xóa lock object; DynamoDB locking đang ở trạng thái deprecated trong tài liệu hiện hành |
| `azurerm` | Azure Blob lease | Cần quyền phù hợp trên storage account/container/blob và khả năng truy cập Azure Blob Storage |
| `gcs` | Cơ chế generation/precondition trên object state | Dựa vào khả năng cập nhật có điều kiện của Cloud Storage; cấu hình bucket và quyền truy cập phải đúng |
| `consul` | Consul session và lock trong key-value store | Cần Consul cluster khả dụng, quyền truy cập và cấu hình session phù hợp |
| `http` | Endpoint lock/unlock do máy chủ HTTP cung cấp | Máy chủ phải triển khai đúng giao thức khóa được Terraform backend hỗ trợ; chỉ khai báo URL không tạo ra lock server |
| `remote` (HCP Terraform/Terraform Enterprise) | Cơ chế khóa state do dịch vụ quản lý | Workspace và quyền truy cập phải được cấu hình đúng; dịch vụ điều phối các run trên cùng state |

Bảng trên là định hướng lựa chọn, không thay thế tài liệu chính thức của backend. Tên tham số, cơ chế mặc định, hỗ trợ workspace và yêu cầu phiên bản có thể thay đổi. Nếu backend không hỗ trợ locking, Terraform không thể tự tạo một distributed lock an toàn chỉ bằng cách thêm cờ CLI.

## 6. Backend local: khóa trong phạm vi máy và hệ thống file

Backend `local` lưu state trong file tại máy chạy Terraform. Đây là lựa chọn đơn giản cho học tập, thử nghiệm hoặc cấu hình cá nhân. Local backend có cơ chế khóa file khi thực hiện thao tác cần khóa, nhưng phạm vi phối hợp phụ thuộc hệ thống file mà tiến trình truy cập.

```hcl
terraform {
  backend "local" {
    path = "terraform.tfstate"
  }
}
```

Khi nhiều tiến trình trên cùng máy cùng truy cập file, cơ chế file locking có thể điều phối chúng. Nếu đặt state trên network file system hoặc đồng bộ file qua dịch vụ khác, độ tin cậy của khóa phụ thuộc hành vi của hệ thống file đó. Không nên giả định local backend cung cấp cơ chế distributed locking phù hợp cho nhiều runner CI/CD độc lập.

Với nhóm hoặc production, thường nên chọn backend từ xa có locking được hỗ trợ rõ ràng, quyền truy cập tập trung và khả năng backup/versioning.

## 7. Backend S3: lockfile và điều kiện quyền truy cập

Backend S3 lưu state dưới dạng object trong bucket. Cơ chế S3-native lockfile được hỗ trợ từ Terraform 1.10.0; với phiên bản tương thích, có thể bật `use_lockfile = true`:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "platform/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Terraform sử dụng object lockfile bên cạnh object state để điều phối thao tác. Danh tính chạy Terraform cần quyền phù hợp trên state object và lockfile object; các thao tác khóa có thể cần đọc, tạo và xóa lockfile. Nếu bucket dùng KMS key riêng, danh tính còn cần quyền mã hóa/giải mã theo chính sách KMS.

Một số cấu hình cũ dùng `dynamodb_table` để lưu lock record. Cơ chế DynamoDB locking đã được đánh dấu deprecated trong tài liệu S3 backend hiện hành; khi thiết kế mới, hãy ưu tiên phương án lockfile được phiên bản Terraform hỗ trợ và lập kế hoạch chuyển đổi nếu đang dùng cấu hình cũ. Kiểm tra tài liệu phiên bản trước khi bỏ bảng DynamoDB vì các workspace hoặc pipeline cũ có thể vẫn đang phụ thuộc vào nó.

S3 versioning giúp khôi phục phiên bản state trước đó nhưng không thay thế lockfile. Bucket policy, mã hóa, versioning, quyền tối thiểu và audit cần được cấu hình cùng nhau.

## 8. Backend AzureRM: khóa bằng Blob lease

AzureRM backend lưu state trong Azure Blob Storage. Backend sử dụng khả năng lease của blob để khóa state khi có thao tác cần locking. Lease tạo cơ chế phối hợp ở phía dịch vụ lưu trữ, phù hợp hơn với nhiều máy hoặc runner cùng truy cập một state so với file lock cục bộ.

Ví dụ cấu hình rút gọn:

```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "tfstatecompany"
    container_name       = "tfstate"
    key                  = "production.terraform.tfstate"
  }
}
```

Danh tính sử dụng backend cần được cấp quyền truy cập blob phù hợp. Có thể dùng Microsoft Entra ID/workload identity hoặc cơ chế xác thực được tổ chức phê duyệt; tránh nhúng access key hoặc secret trực tiếp vào cấu hình được commit.

Nếu lock bị giữ sau khi runner lỗi, kiểm tra lease và tiến trình đang chạy trước khi xử lý. Không xóa blob lock hoặc phá lease thủ công nếu chưa xác định đúng state và lock owner.

## 9. Backend GCS và Consul

### Google Cloud Storage

GCS backend lưu state trong object của bucket và dùng cơ chế cập nhật có điều kiện dựa trên generation để ngăn ghi đè đồng thời. Terraform có thể phát hiện object đã thay đổi giữa lúc đọc và ghi, từ đó từ chối thao tác xung đột.

Ví dụ cấu hình:

```hcl
terraform {
  backend "gcs" {
    bucket = "company-terraform-state"
    prefix = "production/network"
  }
}
```

Bucket cần tồn tại trước khi khởi tạo backend. Danh tính chạy Terraform cần quyền phù hợp để đọc/ghi object; nên bật object versioning và áp dụng retention/backup theo yêu cầu vận hành. Cơ chế generation giúp bảo vệ cập nhật đồng thời nhưng không thay thế backup hoặc phân quyền.

### Consul

Consul backend lưu state trong key-value store và sử dụng session để điều phối khóa. Khóa phụ thuộc vào khả năng hoạt động của Consul cluster, session TTL/renewal và quyền truy cập key-value path. Nếu session bị mất hoặc cluster không khả dụng, thao tác state có thể thất bại hoặc phải chờ.

Consul phù hợp khi tổ chức đã vận hành Consul với mô hình bảo mật, HA và backup phù hợp. Không nên triển khai backend chỉ để có locking nếu nhóm chưa có năng lực vận hành Consul ổn định.

## 10. Backend HTTP và dịch vụ remote

### HTTP backend

HTTP backend có thể hỗ trợ locking nếu máy chủ triển khai các endpoint lock và unlock theo giao thức mà Terraform yêu cầu. Cấu hình có thể chỉ định địa chỉ và HTTP method tương ứng:

```hcl
terraform {
  backend "http" {
    address        = "https://state.example.com/terraform/state"
    lock_address   = "https://state.example.com/terraform/state/lock"
    unlock_address = "https://state.example.com/terraform/state/lock"
    lock_method    = "POST"
    unlock_method  = "DELETE"
  }
}
```

Đây là ví dụ minh họa; endpoint, method, xác thực và định dạng phản hồi phải khớp với server thực tế. Nếu server không triển khai xử lý lock/unlock đúng hợp đồng, việc khai báo `lock_address` không tự tạo ra khóa an toàn. Cần kiểm thử đồng thời từ hai client trước khi dùng backend trong production.

### Remote backend

Backend `remote` kết nối workspace Terraform với HCP Terraform hoặc Terraform Enterprise. Dịch vụ quản lý state và điều phối các run, bao gồm khóa state trong thời gian thực hiện thao tác. Quyền truy cập workspace, policy và cơ chế queue/run của tổ chức quyết định ai có thể khởi chạy hoặc thay đổi state.

Với backend remote, hãy dùng một workspace có quyền và biến môi trường phù hợp, đồng thời hiểu run đang thực thi local hay remote. Không nên giả định rằng chạy lệnh từ máy cá nhân có nghĩa toàn bộ thao tác state diễn ra trên máy đó.

## 11. Backend và workspace: không phải backend nào cũng giống nhau

Workspace cho phép một cấu hình Terraform dùng nhiều state riêng. Khả năng workspace, cách đặt tên object/path và cơ chế khóa theo workspace phụ thuộc backend.

| Backend | Hỗ trợ nhiều workspace | Lưu ý |
|---|---|---|
| `local` | Có | State bổ sung thường nằm dưới thư mục `terraform.tfstate.d` |
| `s3` | Có | Workspace dùng key prefix riêng; cần kiểm soát prefix và quyền trên object |
| `azurerm` | Có | Backend ánh xạ workspace tới blob key theo quy tắc của backend |
| `gcs` | Có | Backend phân tách state theo prefix/workspace path |
| `consul` | Có | Workspace được ánh xạ vào key path riêng |
| `http` | Phụ thuộc server/backend implementation | Cần xác minh server hỗ trợ workspace theo giao thức Terraform |
| `remote` | Có | Workspace là đơn vị quản lý state và run trong dịch vụ |

Khi nhiều workspace cùng dùng một backend, cần xác định khóa có phạm vi theo đúng state/workspace hay không và danh tính có quyền trên những object nào. Không dùng cùng một object key/path cho hai môi trường độc lập. Đổi workspace không di chuyển resource giữa state.

## 12. Thay đổi backend và di chuyển state

Backend được khai báo trong block `terraform`. Sau khi thay đổi cấu hình backend, Terraform yêu cầu khởi tạo lại:

```bash
terraform init
```

Nếu muốn chuyển state hiện tại sang backend mới và backend hỗ trợ migration, dùng:

```bash
terraform init -migrate-state
```

Terraform sẽ hướng dẫn di chuyển state. Trước khi xác nhận, cần kiểm tra nguồn và đích, quyền ghi, workspace, backup và việc không có pipeline khác đang chạy.

Tùy chọn:

```bash
terraform init -reconfigure
```

`-reconfigure` yêu cầu Terraform bỏ liên kết cấu hình backend đã lưu trước đó và khởi tạo lại theo cấu hình hiện tại; nó không thực hiện migration state như `-migrate-state`. Dùng sai tùy chọn có thể khiến Terraform đọc một state khác hoặc không còn nhìn thấy state cũ trong thư mục làm việc hiện tại.

Backend configuration không thể tham chiếu input variable, local value hoặc data source như cấu hình resource thông thường. Khi cần cấu hình theo môi trường, có thể dùng partial configuration và truyền tham số lúc `terraform init -backend-config=...`. Không lưu credential nhạy cảm trong file backend config được commit; Terraform có thể lưu metadata backend trong thư mục `.terraform`, vì vậy cần bảo vệ workspace và artifact tương ứng.

## 13. Xử lý lock conflict và lock bị treo

Khi Terraform báo state đang bị khóa, thông báo thường cung cấp lock ID và metadata của tiến trình đang giữ khóa. Các bước xử lý:

1. Xác định backend, workspace và state path trong thông báo.
2. Kiểm tra pipeline, terminal hoặc runner nào đang thực hiện plan/apply trên state đó.
3. Nếu tiến trình vẫn chạy, chờ hoàn tất hoặc xử lý tiến trình theo quy trình vận hành.
4. Nếu tiến trình đã dừng bất thường, xác minh không còn writer nào hoạt động và lock thực sự bị bỏ lại.
5. Chỉ sau khi xác minh, cân nhắc giải phóng lock bằng lệnh phù hợp.

Terraform có lệnh `force-unlock`:

```bash
terraform force-unlock LOCK_ID
```

Lệnh yêu cầu ID của lock đang giữ state. Nó chỉ xóa khóa; không khôi phục state, không sửa dữ liệu và không hủy resource đang chạy. Chỉ dùng khi chắc chắn lock thuộc thao tác đã kết thúc và không còn tiến trình nào đang ghi state. Force-unlock một khóa còn hoạt động có thể cho phép hai tiến trình cùng thao tác state và gây hỏng dữ liệu.

Không xóa lock record/object, blob lease hoặc Consul key thủ công như bước đầu tiên. Dùng cơ chế của Terraform/backend để xử lý và ghi nhận lý do, người thực hiện, thời điểm cùng lock ID.

## 14. Các lỗi thường gặp và cách xử lý

| Tình huống | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| `Error acquiring the state lock` | Một tiến trình khác đang giữ khóa hoặc lock còn sót sau lỗi | Kiểm tra lock metadata và runner; chờ hoặc xử lý stale lock sau xác minh |
| `Lock Info` hiển thị thao tác đang chạy | Pipeline/terminal khác đang giữ state | Không force-unlock; liên hệ người vận hành tiến trình và chờ hoàn tất |
| Backend không hỗ trợ locking | Backend/server không triển khai cơ chế khóa | Chọn backend có locking hoặc triển khai lock endpoint đúng giao thức |
| S3 không tạo được lockfile | Thiếu quyền trên object, bucket policy hoặc phiên bản/cấu hình chưa hỗ trợ | Kiểm tra `use_lockfile`, quyền S3/KMS và phiên bản Terraform |
| Azure Blob lease thất bại | Thiếu quyền, lease đang tồn tại hoặc storage không truy cập được | Kiểm tra danh tính, blob và lease owner trước khi xử lý |
| GCS báo precondition/generation conflict | Object state đã đổi giữa lúc đọc và ghi | Kiểm tra writer khác và chạy lại sau khi xác định trạng thái mới |
| `terraform init` hỏi migrate/reconfigure | Cấu hình backend thay đổi | Xác định có cần chuyển state hay chỉ khởi tạo lại metadata backend |
| Hai môi trường đọc cùng state | Trùng key/path hoặc cấu hình workspace sai | Tách state key/prefix/workspace và kiểm tra quyền truy cập |

## 15. Thực hành tốt khi chọn và vận hành backend

Với state dùng chung, ưu tiên backend từ xa có locking được hỗ trợ chính thức, quyền truy cập tập trung, mã hóa, versioning/backup và audit. Xác minh cơ chế locking của backend và phiên bản Terraform đang triển khai; đừng suy luận rằng mọi backend đều tự hỗ trợ khóa.

Trong CI/CD, dùng một state key/workspace rõ ràng cho mỗi môi trường, hạn chế số pipeline có quyền apply, đặt `-lock-timeout` phù hợp và tránh chạy nhiều apply đồng thời trên cùng state. Dùng backend credential từ workload identity hoặc secret manager, không ghi secret vào HCL hoặc file backend config được commit.

Khi gặp lock conflict, kiểm tra tiến trình và lock metadata trước khi can thiệp. Chỉ force-unlock khi đã xác minh không còn thao tác đang chạy. Khi thay backend, lập kế hoạch migration, backup và kiểm tra state đích trước khi cho pipeline hoạt động lại.

State locking bảo vệ tính nhất quán khi nhiều tiến trình cùng quản lý một state; backend quyết định cơ chế và điều kiện khóa. Kết hợp backend phù hợp, locking, phân quyền, mã hóa, versioning và quy trình xử lý sự cố giúp Terraform vận hành an toàn trong nhóm và pipeline triển khai hạ tầng.
