# Bảo vệ tệp .tfvars, plan artifacts, cache và thư mục .terraform

Một dự án Terraform thường tạo ra nhiều tệp ngoài mã HCL: tệp biến cục bộ, saved plan, dữ liệu khởi tạo backend, module đã tải và provider plugin cache. Những tệp này có thể chứa giá trị nhạy cảm, thông tin định tuyến tới môi trường, metadata của backend hoặc mã thực thi được tải từ registry. Nếu commit nhầm, đưa lên artifact store công khai hoặc chia sẻ thư mục làm việc giữa các môi trường, nhóm có thể làm lộ bí mật hoặc mở rộng quyền truy cập vào hạ tầng.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, bảo vệ các tệp và dữ liệu sinh ra là một phần của quy trình quản lý hạ tầng an toàn. Bài học này tập trung vào `.tfvars`, saved plan và plan JSON, thư mục `.terraform`, cache provider/module, `.gitignore`, lock file và cách xử lý khi dữ liệu nhạy cảm đã bị đưa vào Git hoặc CI artifact.

## Mục tiêu

Sau bài học, người học có thể:

- Nhận diện dữ liệu có thể xuất hiện trong `.tfvars`, saved plan, plan JSON và thư mục `.terraform`.
- Phân biệt tệp cấu hình cần commit với dữ liệu cục bộ cần bảo vệ.
- Thiết lập `.gitignore` phù hợp cho tệp biến, plan và thư mục làm việc Terraform.
- Quản lý secret qua cơ chế cấp phát runtime thay vì ghi trực tiếp vào repository.
- Bảo vệ saved plan và artifact trong CI/CD bằng quyền truy cập, mã hóa và thời hạn lưu trữ.
- Giải thích vai trò của `.terraform.lock.hcl` và vì sao cần commit file này.
- Cô lập plugin cache, module cache và `TF_DATA_DIR` giữa các môi trường.
- Kiểm tra repository và pipeline để phát hiện tệp nhạy cảm bị theo dõi hoặc phát hành nhầm.
- Ứng phó khi secret hoặc plan artifact đã bị lộ.

## 1. Những tệp Terraform cần được bảo vệ

Một working directory Terraform có thể chứa nhiều loại dữ liệu với mục đích và mức độ nhạy cảm khác nhau.

| Tệp/thư mục | Nội dung thường có | Cách quản lý |
| --- | --- | --- |
| `*.tf` | Cấu hình HCL, có thể vô tình chứa giá trị nhạy cảm | Commit sau khi review, không hardcode secret. |
| `*.tfvars`, `*.tfvars.json` | Giá trị biến theo môi trường, có thể gồm password/token | Thường giữ cục bộ hoặc cấp phát qua secret manager; không commit nếu có dữ liệu nhạy cảm. |
| `*.tfplan`, `tfplan` | Saved plan gồm dữ liệu cấu hình, input và kết quả dự kiến | Xem như dữ liệu nhạy cảm; lưu trong artifact store riêng tư, có thời hạn. |
| `*.json` được xuất từ `terraform show -json` | Biểu diễn máy đọc được của plan/state, có thể chứa giá trị nhạy cảm | Không phát hành công khai; chỉ tạo khi cần và bảo vệ như plan artifact. |
| `.terraform/` | Metadata khởi tạo, backend metadata, module và provider đã tải | Không commit; cô lập theo working directory. |
| Plugin cache | Provider binary được tải về | Không commit; bảo vệ quyền ghi và nguồn binary. |
| `.terraform.lock.hcl` | Phiên bản provider đã chọn và checksum | Commit để tái lập việc cài provider. |
| `crash.log` | Chẩn đoán khi Terraform gặp sự cố, có thể chứa dữ liệu đầu vào hoặc đường dẫn nội bộ | Không commit; kiểm tra trước khi chia sẻ. |

Không phải mọi tệp do Terraform tạo ra đều có cùng mức nhạy cảm. Cần phân biệt dữ liệu sinh ra để chạy cục bộ với metadata cần được review và lưu cùng mã nguồn.

## 2. Tệp .tfvars có thể chứa gì?

Tệp `.tfvars` gán giá trị cho input variables. Nhóm thường dùng chúng để lưu cấu hình theo môi trường như region, instance size, CIDR, tên workspace, account identifier và các thông tin xác thực.

Ví dụ:

```hcl
# production.tfvars — ví dụ minh họa, không commit nếu có secret
region       = "ap-southeast-1"
instance_type = "t3.medium"
db_username  = "application"
db_password  = "REPLACE_WITH_SECRET"
```

`db_password` là dữ liệu nhạy cảm. Nếu tệp này được commit, mọi người có quyền đọc repository có thể truy cập giá trị đó; lịch sử Git và các bản clone cũng có thể giữ lại nội dung.

Không chỉ password mới cần bảo vệ. Tệp biến có thể chứa:

- API token, client secret hoặc private key.
- Tên account, subscription, project và endpoint nội bộ.
- CIDR, subnet, hostname hoặc thông tin topology chưa công bố.
- Tên bucket/state key và cấu hình backend.
- Thông tin tenant hoặc identifier có thể hỗ trợ kẻ tấn công dò tìm môi trường.

Hãy phân loại dữ liệu trước khi quyết định tệp nào được commit. Một tệp `.tfvars` chỉ có region và instance size có thể được quản lý như cấu hình thông thường nếu chính sách tổ chức cho phép; tệp chứa secret phải được bảo vệ chặt hơn.

## 3. Các cách Terraform nạp giá trị biến

Terraform có thể nhận giá trị biến từ nhiều nguồn:

- Giá trị `default` trong `variable` block.
- Tệp `terraform.tfvars` hoặc `terraform.tfvars.json`.
- Các tệp có hậu tố `.auto.tfvars` hoặc `.auto.tfvars.json`.
- Tệp được chỉ định bằng `-var-file`.
- Tham số `-var` trên command line.
- Biến môi trường có tiền tố `TF_VAR_`.

Ví dụ chỉ định tệp biến:

```bash
terraform plan -var-file="environments/staging.tfvars"
```

Ví dụ truyền biến qua môi trường:

```bash
$env:TF_VAR_db_password = "value-injected-by-secret-manager"
terraform plan
Remove-Item Env:TF_VAR_db_password
```

Ví dụ PowerShell trên chỉ minh họa cách một runner nhận biến từ bước cấp phát secret. Không ghi giá trị thật vào script, command log hoặc shell history. Biến môi trường cũng cần được bảo vệ vì tiến trình cùng quyền hoặc công cụ debug có thể đọc environment của runner.

Không truyền secret trực tiếp bằng `-var="db_password=..."` nếu command có thể xuất hiện trong process list, audit log hoặc shell history. Ưu tiên cơ chế secret injection của CI runner hoặc secret manager, đồng thời giới hạn quyền đọc environment và log.

## 4. Đánh dấu sensitive không mã hóa tệp biến

Khai báo `sensitive = true` giúp Terraform che giá trị trong một số output giao diện, chẳng hạn plan text và output thông thường.

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}
```

Đây là nhãn kiểm soát hiển thị, không phải cơ chế mã hóa dữ liệu. Giá trị vẫn có thể được lưu trong state hoặc saved plan khi cần để Terraform thực hiện và so sánh resource. Người có quyền truy cập artifact hoặc state có thể trích xuất giá trị theo cách phù hợp.

Vì vậy:

- Không xem `sensitive = true` là lý do để commit `.tfvars` có password.
- Không xem dấu `sensitive` hoặc ký hiệu che giá trị trong terminal là bằng chứng dữ liệu đã được mã hóa.
- Không chia sẻ file plan chỉ vì output của `terraform show` đã che một số trường.
- Kiểm soát quyền truy cập state, plan và các bản sao của chúng.

## 5. Dùng tệp mẫu an toàn

Có thể lưu một tệp mẫu để mô tả biến cần thiết mà không lưu secret thật.

Ví dụ `terraform.tfvars.example`:

```hcl
region        = "ap-southeast-1"
instance_type = "t3.small"
db_username   = "application"
# db_password được cấp qua secret manager tại runtime
```

Người triển khai tạo tệp local riêng hoặc để pipeline cấp biến khi chạy. Tệp mẫu nên chứa placeholder không thể dùng để xác thực vào hệ thống thật.

Không sao chép một tệp production thật thành `.example` rồi chỉ thay một vài giá trị. Hãy tạo mẫu từ danh sách biến cần thiết và kiểm tra từng dòng trước khi commit.

## 6. Cấu hình .gitignore cho Terraform

`.gitignore` giúp Git bỏ qua các tệp cục bộ chưa được theo dõi. Một cấu hình khởi đầu thường gặp:

```gitignore
# Local variable values; may contain secrets
*.tfvars
*.tfvars.json

# Terraform working directory and downloaded modules/providers
.terraform/

# Local state and backups
*.tfstate
*.tfstate.*

# Saved plan files and exported plan JSON
*.tfplan
tfplan
*.plan
tfplan.json
*.tfplan.json

# Crash diagnostics
crash.log
crash.*.log
```

Tùy dự án, có thể bổ sung tên file artifact riêng như `plan.out`, `plan.json` hoặc `production.tfvars`. Tránh ignore mọi file `*.json` hoặc mọi file `*.hcl` một cách rộng rãi vì có thể làm mất các file cấu hình và test cần commit.

Các nguyên tắc quan trọng:

- Ignore `.terraform/` ở mọi working directory của module.
- Ignore tệp biến local có khả năng chứa secret.
- Ignore saved plan và JSON xuất từ plan.
- Không ignore toàn bộ file `.tf`.
- Không ignore `.terraform.lock.hcl`; file này nên được review và commit.
- Giữ lại các tệp mẫu không có secret, ví dụ `terraform.tfvars.example`.

## 7. .gitignore không bảo vệ file đã được track

Một quy tắc `.gitignore` chỉ ngăn Git tự thêm các file chưa được theo dõi. Nếu `production.tfvars` đã được commit trước đó, thêm `*.tfvars` vào `.gitignore` không xóa file khỏi Git index hoặc lịch sử.

Kiểm tra trạng thái:

```bash
git check-ignore -v production.tfvars
git ls-files -- production.tfvars
git status --short --ignored
```

- `git check-ignore -v` cho biết quy tắc nào đang ignore file.
- `git ls-files` cho biết file đã được Git theo dõi hay chưa.
- `git status --ignored` hỗ trợ xem các file bị ignore trong working tree.

Nếu file đã bị track, cần xử lý index theo quy trình review của nhóm, chẳng hạn bỏ theo dõi file trong commit tiếp theo nhưng giữ bản local. Việc bỏ file khỏi commit mới không xóa bản cũ khỏi Git history hoặc các bản clone.

Nếu secret đã xuất hiện trong commit hoặc artifact mà người không được phép có thể truy cập, hãy xem secret đó là đã lộ và thực hiện quy trình ứng phó ở phần sau. Không dựa vào việc xóa file hoặc rewrite history để coi credential cũ đã an toàn trở lại.

## 8. Vì sao saved plan là dữ liệu nhạy cảm?

Saved plan được tạo bằng `terraform plan -out=...` để lưu kết quả lập kế hoạch cho review và apply sau đó.

```bash
terraform plan -out=deployment.tfplan
terraform show deployment.tfplan
terraform apply deployment.tfplan
```

Saved plan có thể chứa:

- Cấu hình và các giá trị đầu vào dùng để lập plan.
- Giá trị nhạy cảm mà Terraform cần để mô tả thay đổi.
- Dữ liệu state và thông tin liên quan đến resource.
- Backend configuration hoặc metadata cần cho lần apply.
- Giá trị dự kiến của resource và các thuộc tính computed đã biết.

File plan là artifact nhị phân, nhưng không nên coi định dạng nhị phân là mã hóa. Người có file có thể dùng Terraform để xem nội dung; một số giá trị có thể đọc được qua `terraform show` hoặc biểu diễn JSON.

Do đó, saved plan cần mức bảo vệ tương đương dữ liệu cấu hình và state nhạy cảm. Không commit file plan, gửi qua chat công khai hoặc đính kèm vào issue không giới hạn quyền truy cập.

## 9. Plan JSON có thể phơi bày giá trị nhạy cảm

Terraform có thể chuyển saved plan thành JSON để pipeline phân tích:

```bash
terraform show -json deployment.tfplan > deployment-plan.json
```

Plan JSON hữu ích cho policy engine, dashboard và kiểm tra tự động. Tuy nhiên, JSON có thể chứa giá trị thực của thuộc tính nhạy cảm, cùng cấu trúc tài nguyên và thông tin môi trường.

Hãy áp dụng các quy tắc:

- Xem plan JSON là artifact nhạy cảm, kể cả khi plan text đã che giá trị.
- Không đưa toàn bộ JSON vào log build hoặc comment pull request.
- Chỉ xuất JSON khi bước kiểm tra thực sự cần nó.
- Xóa file tạm sau khi hoàn tất phân tích nếu không cần lưu.
- Nếu cần lưu, dùng artifact store riêng tư với quyền truy cập và thời hạn rõ ràng.
- Không dùng công cụ online công khai để phân tích plan JSON của môi trường thật.

## 10. Áp dụng saved plan trong CI/CD

Pipeline thường cần tạo plan ở một job và apply đúng plan đã được review ở job sau. Đây là quy trình hợp lý, nhưng artifact giữa hai job phải được bảo vệ.

Quy trình minh họa:

```mermaid
flowchart TD
    A[Pull request hoặc release] --> B[Inject variables an toàn]
    B --> C[terraform plan -out]
    C --> D[Private artifact store]
    D --> E[Review plan và approval]
    E --> F[Apply đúng saved plan]
    F --> G[Hủy artifact theo retention policy]
```

Các biện pháp bảo vệ:

- Chỉ cho phép pipeline identity và reviewer được phê duyệt tải artifact.
- Bật mã hóa khi truyền và khi lưu ở artifact store.
- Đặt retention ngắn phù hợp với thời gian approval và deployment.
- Ràng buộc artifact với commit, workspace, môi trường và run ID cụ thể.
- Ngăn pull request từ fork hoặc pipeline không tin cậy tải artifact production.
- Không dùng artifact store công khai hoặc link chia sẻ không hết hạn.
- Xóa artifact sau khi hết nhu cầu vận hành theo chính sách lưu trữ.
- Tạo plan mới nếu plan cũ không còn phù hợp với state hoặc thay đổi môi trường.

Saved plan có thể chứa dữ liệu nhạy cảm và gắn với trạng thái state tại thời điểm tạo. Không tái sử dụng một plan cũ chỉ để tiết kiệm thời gian khi state hoặc remote infrastructure đã thay đổi.

## 11. Bảo vệ artifact trong pull request và log

Một số pipeline hiển thị plan trong pull request để reviewer dễ xem. Cần phân biệt phần summary an toàn với toàn bộ plan artifact.

Thực hành phù hợp:

- Đưa summary đã lọc các trường nhạy cảm vào pull request.
- Lưu file plan đầy đủ trong artifact store riêng tư.
- Không tự động in plan JSON hoặc biến môi trường vào log.
- Giới hạn ai có thể xem log của job triển khai.
- Không chia sẻ log production tới workspace hoặc ticket có quyền truy cập rộng hơn.
- Kiểm tra action/plugin bên thứ ba có quyền đọc artifact và environment hay không.

Nếu reviewer cần xem chi tiết, cấp quyền tải artifact có thời hạn và ghi nhận truy cập theo quy trình của tổ chức.

## 12. Thư mục .terraform chứa những gì?

`terraform init` tạo thư mục `.terraform/` trong working directory mặc định. Thư mục này lưu dữ liệu phục vụ quá trình khởi tạo và vận hành Terraform, chẳng hạn:

- Metadata backend và cấu hình khởi tạo đã chọn.
- Module source đã tải về.
- Provider plugin được cài trong working directory.
- Metadata liên quan đến dependency và quá trình init.

Một số backend configuration có thể được lưu trong metadata local của Terraform. Nếu credential được truyền trực tiếp trong backend block hoặc `-backend-config`, dữ liệu nhạy cảm có thể xuất hiện trong `.terraform` và saved plan.

Vì vậy:

- Không commit `.terraform/`.
- Không chia sẻ nguyên thư mục này qua chat, ticket hoặc artifact công khai.
- Không đưa backend password, access key hoặc token trực tiếp vào HCL.
- Dùng environment/credential chain hoặc cơ chế xác thực ngắn hạn để cấp credential khi init.
- Cô lập working directory giữa production, staging và development.

## 13. TF_DATA_DIR và vị trí dữ liệu làm việc

Mặc định Terraform dùng `.terraform/` trong working directory. Biến `TF_DATA_DIR` có thể thay đổi vị trí dữ liệu làm việc này.

Ví dụ:

```bash
export TF_DATA_DIR="/secure-runner-data/terraform/prod-network"
terraform init
terraform plan
```

Trong PowerShell:

```powershell
$env:TF_DATA_DIR = "D:\secure-runner-data\terraform\prod-network"
terraform init
terraform plan
Remove-Item Env:TF_DATA_DIR
```

Khi dùng `TF_DATA_DIR`:

- Chọn một thư mục riêng cho từng working directory và môi trường.
- Bảo đảm quyền filesystem chỉ cấp cho runner hoặc user cần thiết.
- Không đặt thư mục này trong vùng đồng bộ công khai hoặc thư mục chia sẻ rộng.
- Giữ cùng giá trị `TF_DATA_DIR` xuyên suốt các lệnh trong một workflow.
- Khi đổi vị trí dữ liệu, thực hiện init theo quy trình phù hợp và xác nhận backend/workspace trước khi plan.

Đổi `TF_DATA_DIR` không biến dữ liệu thành an toàn tự động. Chính thư mục mới vẫn cần quyền truy cập, mã hóa và chính sách cleanup phù hợp.

## 14. Provider plugin cache và module cache

Terraform tải provider plugin và module source trong quá trình init. Provider plugin là chương trình thực thi có quyền tương tác với API cloud theo credential của runner. Module source có thể chứa HCL và logic được thực thi gián tiếp thông qua Terraform/provider.

Có thể cấu hình plugin cache bằng CLI configuration hoặc biến môi trường `TF_PLUGIN_CACHE_DIR` tùy môi trường chạy.

Ví dụ cấu hình CLI:

```hcl
plugin_cache_dir = "$HOME/.terraform.d/plugin-cache"
```

Cache giúp giảm tải download và tăng tốc init, nhưng cần bảo vệ:

- Không cho job hoặc user không tin cậy ghi vào cache dùng bởi pipeline production.
- Không dùng chung cache có quyền ghi giữa các tenant hoặc repository không tin cậy.
- Dùng provider source rõ ràng và registry được tổ chức chấp thuận.
- Review checksum trong `.terraform.lock.hcl`.
- Không thay thế kiểm tra nguồn provider bằng việc chỉ dùng cache.
- Xóa cache hỏng hoặc không rõ nguồn theo quy trình quản trị runner.

Module cache thường nằm dưới `.terraform/modules` trong working directory. Không sửa nội dung module cache trực tiếp vì Terraform có thể tải lại hoặc thay đổi nó ở lần init tiếp theo. Hãy sửa module source trong repository hoặc module registry có version rõ ràng.

## 15. Phân biệt .terraform và .terraform.lock.hcl

Hai tên này dễ bị nhầm nhưng có mục đích khác nhau.

| Thành phần | Nội dung | Có commit không? |
| --- | --- | --- |
| `.terraform/` | Dữ liệu làm việc local, module và provider đã tải, backend init metadata | Không |
| `.terraform.lock.hcl` | Provider version selection và checksum đã được chấp nhận | Có, thường commit cùng cấu hình |

Lock file giúp các lần `terraform init` chọn cùng provider version và xác minh package theo checksum đã ghi nhận. Nó hỗ trợ khả năng tái lập và kiểm soát thay đổi dependency.

Lock file không phải nơi lưu secret và không thay thế quản lý module version. Provider dependency selections được ghi trong lock file; module source cần version hoặc revision rõ ràng trong cấu hình nguồn module và quy trình quản lý riêng.

Không thêm `.terraform.lock.hcl` vào `.gitignore` cùng với `.terraform/`. Nếu lock file bị bỏ khỏi repository, các máy hoặc pipeline khác nhau có thể chọn provider version khác nhau theo constraint và thời điểm init.

## 16. Ví dụ .gitignore hoàn chỉnh cho dự án

Một dự án có thể bắt đầu bằng:

```gitignore
# Terraform local working data
.terraform/

# Local variable files
*.tfvars
*.tfvars.json

# State and local state backups
*.tfstate
*.tfstate.*

# Saved plans and plan exports
*.tfplan
tfplan
*.plan
tfplan.json
*.tfplan.json

# Crash logs
crash.log
crash.*.log
```

Các tệp sau thường vẫn được commit sau review:

```text
main.tf
variables.tf
outputs.tf
providers.tf
versions.tf
terraform.tfvars.example
.terraform.lock.hcl
```

Tùy dự án có thể cần thêm pattern cho tên artifact cụ thể. Hãy kiểm tra bằng `git check-ignore -v` và `git status` để bảo đảm quy tắc ignore không vô tình chặn file cấu hình cần theo dõi.

## 17. Không để secret lọt vào lịch sử Git

Nếu `.tfvars` có secret được commit, xóa file ở commit mới chỉ xử lý trạng thái hiện tại của branch. Secret có thể vẫn tồn tại trong:

- Git history và tag.
- Fork, mirror, clone local và bundle.
- Pull request diff, code review cache và notification.
- CI workspace, build log và artifact.
- Backup repository hoặc hệ thống lưu trữ khác.

Khi phát hiện secret đã bị commit:

1. Xác định loại credential, môi trường, phạm vi quyền và thời gian có thể bị truy cập.
2. Thu hồi hoặc rotate credential ngay theo quy trình incident response.
3. Kiểm tra audit log để xác định việc sử dụng bất thường.
4. Hạn chế quyền truy cập artifact, log và repository có chứa secret.
5. Xử lý Git history theo quy trình tổ chức nếu cần, nhưng không trì hoãn rotation để chờ rewrite history.
6. Xóa artifact và bản sao có thể thu hồi theo retention policy.
7. Thay secret bằng cơ chế runtime injection hoặc secret manager.
8. Thêm secret scanning và kiểm tra `.gitignore` vào pipeline.

Rewrite history không thể bảo đảm xóa mọi bản clone hoặc bản sao bên ngoài. Credential cũ phải được xem là không còn đáng tin cậy sau khi lộ.

## 18. Quyền truy cập và cleanup của CI runner

Runner có thể giữ lại working directory, `.terraform/`, tfvars, saved plan và log sau khi job hoàn thành. Nếu runner tái sử dụng giữa nhiều job hoặc repository, dữ liệu có thể vượt qua ranh giới tin cậy.

Biện pháp kiểm soát:

- Ưu tiên runner ephemeral cho job xử lý production secret.
- Nếu runner persistent, dùng workspace riêng và cleanup sau job.
- Giới hạn quyền filesystem cho user chạy Terraform.
- Không mount thư mục credential hoặc cache production vào job từ fork không tin cậy.
- Không cho pipeline untrusted đọc biến môi trường của pipeline production.
- Xóa tfvars, plan, JSON export và file log tạm sau khi hoàn thành.
- Kiểm soát cache dùng chung bằng quyền ghi, nguồn job và checksum.
- Đặt retention cho artifact và log theo mức độ nhạy cảm.

Cleanup cần xác định rõ thư mục thuộc job hiện tại. Không dùng lệnh xóa rộng trên runner dùng chung nếu có thể tác động dữ liệu của job khác.

## 19. Kiểm tra trước khi commit hoặc phát hành artifact

Checklist cho pull request:

- Không có secret literal trong `.tf`, `.tfvars.example`, script hoặc test fixture.
- Tệp `.tfvars` local và `.tfvars.json` bị ignore đúng phạm vi.
- `.terraform/` không xuất hiện trong staged files.
- Saved plan và plan JSON không được commit.
- `.terraform.lock.hcl` được giữ lại và review khi provider thay đổi.
- Không có crash log hoặc debug artifact chứa input nhạy cảm.
- Các module/provider source có nguồn rõ ràng.
- Pipeline không in toàn bộ environment hoặc plan JSON vào log.

Checklist cho artifact:

- Artifact được lưu ở nơi riêng tư.
- Quyền download giới hạn cho người và job được phép.
- Artifact được mã hóa khi truyền và khi lưu.
- Có commit SHA, run ID, workspace và môi trường gắn với artifact.
- Có thời hạn hết hạn và cleanup rõ ràng.
- Không chia sẻ link artifact ra ngoài phạm vi review.
- Plan được tạo mới nếu state hoặc môi trường thay đổi.

## 20. Lỗi thường gặp và cách xử lý

| Biểu hiện | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| `.tfvars` vẫn xuất hiện trong `git status` | Pattern ignore sai hoặc file đã được track | Dùng `git check-ignore -v` và `git ls-files`; xử lý index theo quy trình. |
| `.terraform/` xuất hiện trong commit | Thiếu rule ignore hoặc force-add | Thêm `.terraform/`, bỏ theo dõi file đã track và review staged files. |
| Secret bị che trong terminal nhưng vẫn có trong plan | `sensitive = true` chỉ kiểm soát hiển thị | Bảo vệ saved plan và state như dữ liệu nhạy cảm. |
| Plan JSON chứa password | `terraform show -json` biểu diễn dữ liệu cần cho automation | Không log hoặc công khai JSON; giới hạn quyền và thời hạn. |
| Runner job sau thấy file của job trước | Workspace hoặc runner được tái sử dụng mà không cleanup | Dùng ephemeral runner hoặc workspace tách biệt, cleanup đúng phạm vi. |
| Provider cache bị thay đổi ngoài dự kiến | Cache có quyền ghi quá rộng hoặc nguồn package không đáng tin | Cô lập cache, dùng registry tin cậy và xác minh checksum lock file. |
| `terraform init` tải lại module/provider | `.terraform/` đã bị cleanup hoặc working directory mới | Chạy init đúng quy trình; lock file giúp giữ provider selection. |
| Pipeline dùng provider version khác local | Lock file không được commit hoặc bị thay đổi | Commit `.terraform.lock.hcl`, review update và dùng init ở chế độ phù hợp. |
| Secret vẫn còn sau khi xóa file khỏi branch | Secret tồn tại trong Git history hoặc artifact | Rotate/revoke, audit, thu hồi artifact và xử lý history. |
| Saved plan không thể apply ở job sau | Artifact sai run/workspace, state đã thay đổi hoặc context khác | Gắn metadata, giữ đúng artifact và tạo plan mới khi context thay đổi. |

## 21. Quy trình quản lý tệp và artifact an toàn

Một workflow có thể thực hiện theo thứ tự:

1. Viết HCL không chứa credential literal.
2. Commit `.terraform.lock.hcl` và các tệp cấu hình đã review.
3. Đặt `.tfvars`, state local, plan và `.terraform/` vào danh sách ignore phù hợp.
4. Cấp secret vào runner qua secret manager hoặc identity ngắn hạn.
5. Khởi tạo Terraform trong working directory riêng của job.
6. Tạo saved plan và lưu trong artifact store riêng tư.
7. Chỉ hiển thị summary đã lọc dữ liệu cho reviewer.
8. Apply đúng saved plan sau approval trong cùng context hợp lệ.
9. Thu hồi secret runtime và cleanup tệp tạm theo policy.
10. Kiểm tra log/artifact retention và ghi nhận kết quả triển khai.

```mermaid
flowchart TD
    A[Reviewed HCL and lock file] --> B[Private CI runner]
    B --> C[Inject short-lived credentials]
    C --> D[Init in isolated working directory]
    D --> E[Create saved plan]
    E --> F[Private encrypted artifact store]
    F --> G[Review summary and approve]
    G --> H[Apply approved plan]
    H --> I[Cleanup local files and expire artifact]
```

## 22. Bài thực hành

Tạo một repository Terraform nhỏ và mô phỏng cách tách file cấu hình được commit khỏi dữ liệu local cần bảo vệ. Không sử dụng secret thật.

Ví dụ cấu trúc:

```text
terraform-lab/
├── .gitignore
├── .terraform.lock.hcl
├── main.tf
├── variables.tf
├── terraform.tfvars.example
└── tests/
```

Nội dung `variables.tf`:

```hcl
variable "environment" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}
```

Nội dung `terraform.tfvars.example`:

```hcl
environment = "development"
# db_password được cấp từ secret manager khi chạy
```

Thực hiện:

1. Tạo `.gitignore` theo ví dụ của bài học.
2. Tạo một tệp `development.tfvars` chứa giá trị giả, không dùng credential thật.
3. Dùng `git check-ignore -v development.tfvars` để xác minh rule ignore.
4. Dùng `git status --short --ignored` để xem tệp nào bị ignore.
5. Khởi tạo Terraform trong working directory lab và quan sát `.terraform/` được tạo.
6. Kiểm tra `.terraform.lock.hcl` được tạo hoặc cập nhật; giữ file này trong danh sách cần commit.
7. Tạo saved plan bằng `terraform plan -out=lab.tfplan` trong cấu hình lab phù hợp.
8. Dùng `terraform show lab.tfplan` để quan sát artifact và thảo luận vì sao cần bảo vệ nó.
9. Nếu xuất JSON, lưu trong file tạm local và không commit hoặc đưa vào log.
10. Xóa plan và file biến giả sau khi hoàn tất; xác minh staged files không chứa dữ liệu local.

Có thể hoàn thành bài bằng phân tích tĩnh nếu không có Terraform runtime. Không dùng tài khoản production hoặc secret thật trong lab.

## Tự kiểm tra

- Vì sao `.tfvars` có thể chứa dữ liệu nhạy cảm?
- `sensitive = true` bảo vệ điều gì và không bảo vệ điều gì?
- Vì sao saved plan và JSON export cần được bảo vệ như dữ liệu nhạy cảm?
- `.gitignore` có tác dụng gì với file đã được Git track?
- Vì sao cần commit `.terraform.lock.hcl` nhưng ignore `.terraform/`?
- `.terraform/` có thể lưu những metadata nào?
- `TF_DATA_DIR` thay đổi điều gì và cần bảo vệ thư mục mới ra sao?
- Provider plugin cache có rủi ro gì nếu nhiều job không tin cậy cùng ghi?
- Pipeline nên kiểm soát quyền truy cập và retention của plan artifact thế nào?
- Cần làm gì khi secret đã bị commit hoặc đưa vào artifact công khai?

## Tài liệu tham khảo

- Terraform input variables: https://developer.hashicorp.com/terraform/language/values/variables
- Terraform CLI configuration: https://developer.hashicorp.com/terraform/cli/config/config-file
- Terraform dependency lock file: https://developer.hashicorp.com/terraform/language/files/dependency-lock
- Terraform saved plan: https://developer.hashicorp.com/terraform/cli/commands/plan
- Terraform show: https://developer.hashicorp.com/terraform/cli/commands/show
