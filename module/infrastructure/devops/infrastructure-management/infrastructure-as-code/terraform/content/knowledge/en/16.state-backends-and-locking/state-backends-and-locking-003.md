# Khai báo backend và sử dụng partial configuration khi phù hợp

## Backend quyết định Terraform lưu state ở đâu

Terraform cần state để liên kết địa chỉ resource trong cấu hình với đối tượng thực tế mà provider quản lý. Backend xác định nơi Terraform lưu state và cách Terraform truy cập state đó. Nếu không khai báo backend, Terraform sử dụng local backend và lưu state trong thư mục làm việc. Với nhóm phát triển hoặc pipeline CI/CD, remote backend thường phù hợp hơn vì state có thể được lưu tập trung, kiểm soát quyền truy cập và hỗ trợ khóa state khi nhiều người cùng thao tác.

Backend được khai báo trong khối `terraform` của root module. Ví dụ dưới đây dùng Amazon S3 làm nơi lưu state:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/production/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Trong ví dụ, `bucket`, `key` và `region` xác định vị trí state; `encrypt` yêu cầu mã hóa phía server cho đối tượng S3; `use_lockfile` bật cơ chế khóa dựa trên file khóa của S3 (yêu cầu Terraform hỗ trợ tính năng này, từ phiên bản 1.10). Backend S3 cũng cần quyền phù hợp để đọc, ghi và xóa lock file khi khóa được sử dụng.

Backend là một phần của cấu hình khởi tạo Terraform, không phải resource được tạo bởi provider trong cùng cấu hình. Terraform phải biết backend trước khi có thể đọc state để lập kế hoạch. Vì vậy, cấu hình backend có một số giới hạn khác với biểu thức HCL thông thường.

## Local backend và remote backend

**Local backend** lưu state trên filesystem của máy đang chạy Terraform. Đây là mặc định nếu root module không khai báo backend:

```hcl
terraform {
  # Không khai báo backend: Terraform dùng local backend.
}
```

Local backend thuận tiện cho thử nghiệm cá nhân và môi trường học tập. Tuy nhiên, nếu nhiều người cùng thao tác, state có thể bị phân tán trên các máy khác nhau; việc chia sẻ, sao lưu, phân quyền và phối hợp ghi state cần được tổ chức riêng.

**Remote backend** lưu state ở một dịch vụ hoặc hệ thống dùng chung. Tùy backend, nó có thể cung cấp lưu trữ bền vững, mã hóa, phân quyền, lịch sử phiên bản, workspace và state locking. Các ví dụ phổ biến gồm S3, Azure Blob Storage, Google Cloud Storage, Terraform Cloud và các dịch vụ backend khác được Terraform hỗ trợ.

Không phải mọi remote backend đều có cùng tính năng. Khi chọn backend, cần kiểm tra tài liệu backend cụ thể về mã hóa, locking, workspace, versioning, quyền truy cập và giới hạn vận hành. Remote backend không tự động bảo đảm an toàn nếu bucket/container công khai, quyền quá rộng hoặc credential bị lộ.

## Khai báo backend trong khối terraform

Một root module chỉ khai báo một backend. Cấu hình backend thuộc về root module được chạy; child module không tự chọn backend riêng và sử dụng state của root module gọi nó.

Ví dụ cấu hình backend AzureRM có thể có dạng:

```hcl
terraform {
  backend "azurerm" {
    resource_group_name  = "rg-terraform-state"
    storage_account_name = "companytfstate"
    container_name       = "tfstate"
    key                  = "production/network.tfstate"
  }
}
```

Ví dụ GCS:

```hcl
terraform {
  backend "gcs" {
    bucket = "company-terraform-state"
    prefix = "production/network"
  }
}
```

Các thuộc tính và cơ chế xác thực khác nhau theo backend. Hãy dùng đúng tên tham số theo tài liệu của backend đang chọn; không sao chép thuộc tính của S3 sang AzureRM hoặc GCS vì Terraform sẽ không hiểu chúng như nhau.

### Backend configuration phải là giá trị tĩnh

Terraform khởi tạo backend trước khi đánh giá phần còn lại của cấu hình. Vì vậy, các thuộc tính trong backend block không thể tham chiếu `var.*`, `local.*`, `data.*`, resource attribute hoặc output của module.

Ví dụ sau không hợp lệ:

```hcl
variable "state_bucket" {
  type = string
}

terraform {
  backend "s3" {
    bucket = var.state_bucket
    key    = "production/terraform.tfstate"
    region = "ap-southeast-1"
  }
}
```

Terraform không thể đọc `var.state_bucket` để xác định backend, bởi state cần được mở trước khi Terraform có thể đánh giá các biến và biểu thức cấu hình thông thường. Backend block phải dùng giá trị tĩnh, hoặc để trống một phần và cung cấp giá trị còn thiếu qua partial configuration khi chạy `terraform init`.

## Partial configuration là gì?

Partial configuration cho phép khai báo loại backend trong HCL nhưng chỉ điền một phần thuộc tính. Các giá trị còn lại được cung cấp lúc khởi tạo bằng một hoặc nhiều tùy chọn `-backend-config`.

Cách này hữu ích khi nhiều môi trường dùng cùng một root module nhưng có bucket, container, key hoặc prefix khác nhau. Mã HCL có thể giữ các thiết lập chung; thông tin định tuyến state theo môi trường được cấp riêng khi chạy init.

Ví dụ root module chỉ khai báo những thiết lập chung:

```hcl
terraform {
  backend "s3" {
    encrypt      = true
    use_lockfile = true
  }
}
```

Tạo file cấu hình backend cho production, ví dụ `backend/production.s3.tfbackend`:

```hcl
bucket = "company-terraform-state"
key    = "network/production/terraform.tfstate"
region = "ap-southeast-1"
```

Khởi tạo backend bằng file đó:

```bash
terraform init -backend-config="backend/production.s3.tfbackend"
```

Đối với staging, có thể dùng file riêng với key khác:

```hcl
bucket = "company-terraform-state"
key    = "network/staging/terraform.tfstate"
region = "ap-southeast-1"
```

```bash
terraform init -backend-config="backend/staging.s3.tfbackend"
```

Hai file cấu hình trên minh họa cách chọn vị trí state cho từng môi trường. Cần bảo đảm mỗi môi trường có key hoặc workspace phù hợp và không vô tình trỏ nhiều môi trường độc lập vào cùng một state.

File có đuôi `.tfbackend` không được Terraform tự động nạp chỉ vì nằm trong thư mục dự án. Phải truyền rõ ràng qua `-backend-config` khi chạy `terraform init`. File này chỉ chứa các thuộc tính cấu hình backend, không phải một tệp HCL module thông thường và không được đặt trong khối `terraform` khác.

## Cung cấp partial configuration qua dòng lệnh

Ngoài file cấu hình, có thể truyền từng thuộc tính trực tiếp:

```bash
terraform init \
  -backend-config="bucket=company-terraform-state" \
  -backend-config="key=network/production/terraform.tfstate" \
  -backend-config="region=ap-southeast-1"
```

Mỗi `-backend-config` bổ sung một giá trị cho cấu hình backend. Cách này phù hợp với một số pipeline tạo tham số theo môi trường, nhưng lệnh có thể dài và khó quản lý khi backend có nhiều thuộc tính. Một file `.tfbackend` thường dễ review hơn đối với các giá trị không bí mật và có cấu trúc.

Không nên truyền mật khẩu, access key hoặc token trực tiếp qua đối số dòng lệnh. Đối số có thể xuất hiện trong shell history, danh sách tiến trình, log pipeline hoặc thông tin chẩn đoán. Nếu backend hỗ trợ xác thực bằng environment variables, workload identity hoặc credential chain, hãy ưu tiên các cơ chế đó. Cách xác thực cụ thể phụ thuộc backend; không giả định mọi backend dùng cùng tên biến môi trường.

## Cách Terraform hợp nhất các nguồn cấu hình backend

Khi dùng partial configuration, Terraform hợp nhất các giá trị theo thứ tự từ cấu hình trong backend block đến các nguồn được truyền khi init. Các giá trị cung cấp sau có thể ghi đè giá trị cùng tên đã cung cấp trước đó.

Thứ tự thực tế:

1. Các thuộc tính được khai báo tĩnh trong `backend` block.
2. Các file được truyền theo thứ tự bằng `-backend-config=PATH`.
3. Các cặp `-backend-config="KEY=VALUE"` được truyền sau đó.

Ví dụ, nếu backend block có `encrypt = true` và file `.tfbackend` cung cấp `bucket`, `key`, `region`, Terraform kết hợp chúng thành một cấu hình backend đầy đủ. Nếu một thuộc tính được khai báo lại ở nguồn sau, giá trị ở nguồn sau được dùng.

Việc ghi đè có thể hữu ích để pipeline dùng cùng file cơ sở nhưng thay một key hoặc thuộc tính theo môi trường. Tuy nhiên, quá nhiều lớp cấu hình dễ khiến người vận hành khó biết backend cuối cùng trỏ đến đâu. Nên giữ số nguồn cấu hình nhỏ, đặt tên file rõ ràng và review giá trị cuối cùng trước khi init.

## Partial configuration và xác thực backend

Partial configuration chỉ giải quyết cách cung cấp tham số backend; nó không tự cung cấp credential. Terraform vẫn cần xác thực với dịch vụ lưu state để đọc, ghi hoặc khóa state.

Với S3, provider backend có thể dùng credential chain của AWS SDK, chẳng hạn profile đã cấu hình, biến môi trường hoặc IAM role gắn với máy/runner. Với AzureRM hoặc GCS, cần dùng cơ chế danh tính và xác thực phù hợp với nền tảng tương ứng. Nếu chạy trong CI/CD, nên ưu tiên danh tính tạm thời hoặc workload identity thay vì lưu access key dài hạn.

Các giá trị như bucket, region, container hoặc key thường không phải secret, nhưng vẫn có thể tiết lộ tên tài khoản, dự án hoặc cấu trúc môi trường. Thông tin xác thực phải được bảo vệ riêng và cấp quyền tối thiểu. Không đặt secret trong file `.tfbackend` được commit.

Terraform có thể lưu cấu hình backend đã khởi tạo trong metadata dưới thư mục `.terraform`. Một số giá trị được truyền qua `-backend-config` cũng có thể được lưu trong metadata này và trong saved plan. Do đó:

- Không truyền bí mật trực tiếp qua `-backend-config` nếu backend có cách xác thực qua môi trường.
- Không commit thư mục `.terraform` hoặc saved plan vào repository.
- Bảo vệ artifact plan và thư mục làm việc của runner.
- Giới hạn quyền đọc file metadata, log và artifact có thể chứa thông tin backend.
- Dùng secret manager hoặc cơ chế danh tính của nền tảng để cấp credential cho tiến trình Terraform.

## Khi nào cần terraform init -reconfigure hoặc -migrate-state?

`terraform init` khởi tạo backend, cài provider và chuẩn bị các module cần thiết. Khi backend block hoặc các tham số partial configuration thay đổi, Terraform có thể yêu cầu chạy init lại để cập nhật cấu hình backend.

### Dùng -reconfigure khi muốn chọn lại backend mà không di chuyển state

```bash
terraform init -reconfigure \
  -backend-config="backend/staging.s3.tfbackend"
```

`-reconfigure` yêu cầu Terraform bỏ qua cấu hình backend đã lưu trước đó trong thư mục làm việc và khởi tạo theo cấu hình hiện tại. Nó không sao chép state từ backend cũ sang backend mới. Chỉ dùng khi bạn chủ động muốn cấu hình lại nơi Terraform đọc state và đã xác nhận state đích đúng.

Nếu backend đích chưa có state, Terraform có thể coi đó là một state mới. Điều này đặc biệt nguy hiểm nếu người vận hành nghĩ rằng state cũ đã được chuyển sang nhưng thực tế chỉ đổi cấu hình kết nối. Trước khi dùng `-reconfigure`, hãy xác minh backend đích có đúng state và đúng workspace cần làm việc.

### Dùng -migrate-state khi muốn chuyển state sang backend mới

```bash
terraform init -migrate-state \
  -backend-config="backend/production.s3.tfbackend"
```

`-migrate-state` yêu cầu Terraform di chuyển state hiện có từ backend cũ sang backend mới nếu quá trình migration được hỗ trợ. Terraform thường hiển thị yêu cầu xác nhận trước khi sao chép. Cần xác minh quyền đọc backend nguồn, quyền ghi backend đích, backup state và đúng workspace trước khi chấp nhận.

Không dùng `-force-copy` để tự động chấp thuận migration trong quy trình thông thường nếu chưa có hàng rào review riêng. Với state production, nên có kế hoạch bảo trì, backup và xác nhận rằng không có tiến trình Terraform khác đang thao tác.

### So sánh hai tùy chọn

| Tùy chọn | Mục đích | Có di chuyển state? | Khi phù hợp |
|---|---|---|---|
| `terraform init -reconfigure` | Khởi tạo lại với cấu hình backend mới, bỏ cấu hình backend đã cache | Không | Khi chủ động chọn backend/state đích đã tồn tại hoặc cần kết nối lại đúng cấu hình |
| `terraform init -migrate-state` | Chuyển state từ backend hiện tại sang backend mới | Có, nếu migration thành công và được xác nhận | Khi chuyển nơi lưu state và muốn giữ nguyên binding tài nguyên |

Không chọn hai tùy chọn này chỉ để xử lý một thông báo init mà chưa xác định nguyên nhân. Trước hết, đọc thông báo, xác định backend hiện tại và backend đích, sau đó chọn hành động phù hợp.

## Workspace và cách chọn state

Một backend có thể hỗ trợ nhiều workspace hoặc cách phân vùng state khác nhau. Workspace cho phép một cấu hình root module làm việc với các state độc lập, nhưng không phải mọi backend đều hỗ trợ workspace giống nhau hoặc có cùng quy tắc lưu trữ.

Với S3 backend, có thể cấu hình `workspace_key_prefix` để xác định prefix lưu state của các workspace không mặc định. Terraform thường dùng key được khai báo cho workspace `default`; các workspace khác được đặt dưới prefix và tên workspace theo quy tắc của backend. Hãy kiểm tra tài liệu S3 backend và giá trị cấu hình thực tế trước khi suy luận đường dẫn object.

Kiểm tra workspace đang chọn:

```bash
terraform workspace show
```

Liệt kê workspace:

```bash
terraform workspace list
```

Workspace không thay thế hoàn toàn việc tách môi trường. Với hệ thống production có yêu cầu quyền, vòng đời hoặc lịch phát hành riêng, có thể cần root module, backend hoặc quy trình phê duyệt tách biệt. Cần chọn ranh giới state dựa trên quyền sở hữu và vòng đời hạ tầng, không chỉ dựa vào sự tiện lợi của tên workspace.

## State locking và vai trò của backend

State locking ngăn nhiều tiến trình Terraform cùng lúc ghi state khi backend hỗ trợ khóa. Terraform tự yêu cầu khóa cho các thao tác có thể ghi state; nếu khóa đang được tiến trình khác giữ, thao tác mới thường phải chờ hoặc thất bại theo cấu hình timeout.

Ví dụ chờ tối đa năm phút để lấy khóa:

```bash
terraform plan -lock-timeout=5m
```

Khóa giúp tránh ghi đè state do các thao tác đồng thời, nhưng không phải cơ chế phân quyền và không thay thế review. Không phải mọi backend đều hỗ trợ locking; cần xác minh tính năng và cấu hình của backend cụ thể.

Với S3 backend, `use_lockfile = true` bật cơ chế lock file. Danh tính Terraform cần quyền thích hợp đối với state object và lock object; đặc biệt phải có quyền tạo, đọc và xóa lock file theo hướng dẫn backend. Không xóa lock file bằng tay chỉ vì thấy nó tồn tại: trước hết xác minh có tiến trình đang chạy hay không và dùng quy trình xử lý lock được Terraform hỗ trợ.

Lệnh `terraform force-unlock LOCK_ID` chỉ nên dùng khi đã xác minh khóa thuộc về một thao tác bị dừng bất thường và không còn tiến trình hợp lệ đang sử dụng state. Mở khóa sai có thể cho phép hai tiến trình cùng ghi state, gây hỏng hoặc mất cập nhật. Đây không phải cách khắc phục thường xuyên cho lỗi lấy khóa.

## Quy trình khai báo backend với partial configuration

Một quy trình thực tế có thể thực hiện theo các bước:

1. **Chọn backend:** xác định yêu cầu về lưu trữ, mã hóa, phân quyền, versioning, workspace và locking.
2. **Khai báo backend block:** chọn đúng loại backend và đặt các thuộc tính tĩnh dùng chung.
3. **Tạo file partial configuration:** đặt bucket/container, key/prefix, region hoặc tham số môi trường trong file riêng; không đưa credential vào file.
4. **Cấp xác thực:** dùng credential chain, profile, workload identity hoặc secret manager theo backend.
5. **Khởi tạo:** chạy `terraform init -backend-config=...` và xác nhận Terraform kết nối đúng backend.
6. **Kiểm tra state:** xác minh workspace, liệt kê resource và output để chắc chắn đang đọc đúng state.
7. **Review kế hoạch:** chạy validate và plan; kiểm tra Terraform có đề xuất tạo lại toàn bộ tài nguyên ngoài dự kiến hay không.
8. **Quản lý thay đổi backend:** dùng `-migrate-state` khi cần chuyển state; dùng `-reconfigure` khi chỉ muốn kết nối lại theo cấu hình mới mà không copy state.

Ví dụ chuỗi lệnh kiểm tra sau init:

```bash
terraform init -backend-config="backend/production.s3.tfbackend"
terraform workspace show
terraform state list
terraform validate
terraform plan
```

Nếu `terraform state list` trả về rỗng trong khi môi trường đáng lẽ có tài nguyên, hãy dừng lại và xác minh backend, key, workspace và quyền truy cập. Không chạy apply chỉ để thử; Terraform có thể đề xuất tạo mới toàn bộ hạ tầng vì đang đọc một state trống hoặc sai môi trường.

## Lỗi thường gặp và cách xử lý

**Backend block tham chiếu biến Terraform.** Backend được khởi tạo trước khi Terraform đánh giá input variable, local hoặc data source. Chuyển các giá trị thay đổi theo môi trường sang partial configuration và truyền qua `-backend-config`.

**File `.tfbackend` không được nạp.** Terraform không tự động đọc file chỉ dựa vào phần mở rộng. Kiểm tra lệnh init có truyền đúng `-backend-config=PATH` và đường dẫn có đúng working directory không.

**Thiếu thuộc tính bắt buộc sau khi dùng partial configuration.** Kiểm tra backend block, các file được truyền và các cặp `KEY=VALUE`. Đảm bảo cấu hình hợp nhất cuối cùng có đủ thuộc tính bắt buộc theo tài liệu backend.

**Backend trỏ nhầm state.** Kiểm tra bucket/container, key/prefix, region, workspace và metadata `.terraform`. Nếu state list rỗng hoặc khác môi trường dự kiến, dừng trước khi plan/apply và xác minh lại cấu hình.

**Dùng nhầm -reconfigure thay cho -migrate-state.** `-reconfigure` không sao chép state. Nếu mục tiêu là chuyển state, dùng `-migrate-state` theo quy trình có backup và xác nhận.

**Credential bị lưu trong file cấu hình hoặc log.** Thu hồi/luân chuyển credential nếu đã lộ, chuyển sang cơ chế xác thực qua môi trường hoặc danh tính tạm thời, bảo vệ `.terraform` và saved plan, không commit bí mật vào Git.

**Không lấy được state lock.** Kiểm tra tiến trình Terraform khác, lock ID, quyền backend và timeout. Chỉ force-unlock sau khi xác minh chắc chắn không còn tiến trình đang giữ khóa hợp lệ.

## Kết luận

Backend xác định nơi Terraform lưu state và cách truy cập state; remote backend có thể bổ sung chia sẻ tập trung, phân quyền và locking tùy dịch vụ. Backend block phải dùng cấu hình tĩnh vì Terraform cần khởi tạo backend trước khi đánh giá biến và biểu thức HCL thông thường. Partial configuration cho phép để trống một số thuộc tính rồi cung cấp chúng qua file `.tfbackend` hoặc `-backend-config` khi chạy init, phù hợp khi nhiều môi trường dùng chung cấu hình nhưng lưu state ở các vị trí khác nhau. Hãy phân biệt `-reconfigure` với `-migrate-state`, bảo vệ credential và metadata backend, xác minh workspace/state sau init, rồi review plan trước khi apply để tránh thao tác nhầm state hoặc tạo lại hạ tầng ngoài ý muốn.
