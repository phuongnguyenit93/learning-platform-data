# Dữ liệu nhạy cảm có thể xuất hiện trong trạng thái

Infrastructure as Code (IaC) giúp quản lý hạ tầng bằng cấu hình có thể review và tái tạo. Tuy nhiên, để theo dõi tài nguyên đã tạo, các công cụ như Terraform lưu lại nhiều thuộc tính của tài nguyên trong state. Những thuộc tính này có thể bao gồm mật khẩu, token, private key, chuỗi kết nối, dữ liệu khởi tạo máy chủ hoặc thông tin nhạy cảm do provider trả về.

Một giá trị được đánh dấu `sensitive` có thể được che trong một số đầu ra của Terraform, nhưng điều đó không đồng nghĩa giá trị đã được mã hóa hoặc loại khỏi state. Vì vậy, state và các artifact liên quan như saved plan cần được bảo vệ như dữ liệu bí mật. Quản lý an toàn state là một phần thiết yếu của quản lý bí mật và quy trình CI/CD.

## 1. Vì sao state có thể chứa dữ liệu nhạy cảm?

Terraform state lưu thông tin cần thiết để liên kết các địa chỉ tài nguyên trong cấu hình với tài nguyên thực tế và hỗ trợ các lần plan/apply tiếp theo. Tùy tài nguyên và provider, state có thể chứa:

- Thuộc tính đầu vào như password, secret key, token hoặc private key.
- Thuộc tính trả về từ API của nhà cung cấp, ví dụ connection string hoặc thông tin truy cập.
- Nội dung user data, cloud-init hoặc script cấu hình máy chủ.
- Dữ liệu từ data source, bao gồm giá trị bí mật được đọc từ secret manager.
- Output của root module, kể cả output được đánh dấu `sensitive`.
- Metadata về tài nguyên, định danh, địa chỉ nội bộ và cấu trúc mạng có thể hỗ trợ kẻ tấn công lập bản đồ hệ thống.

Ví dụ, một cấu hình database có thể nhận mật khẩu từ biến:

```hcl
variable "database_password" {
  description = "Mật khẩu quản trị database"
  type        = string
  sensitive   = true
}

resource "example_database" "app" {
  name     = "orders"
  username = "app_admin"
  password = var.database_password
}
```

`sensitive = true` yêu cầu Terraform hạn chế hiển thị giá trị trong một số giao diện và thông báo. Nếu provider lưu thuộc tính `password` vào state, giá trị thực vẫn có thể nằm trong state. Người có quyền đọc state có thể lấy được giá trị đó.

Một số provider có thể không lưu lại giá trị bí mật hoặc có cơ chế đặc biệt, nhưng không nên giả định như vậy. Cần kiểm tra hành vi của tài nguyên và provider cụ thể, đồng thời thiết kế quyền truy cập dựa trên giả định state có thể chứa dữ liệu nhạy cảm.

## 2. `sensitive` che hiển thị, không loại bỏ dữ liệu khỏi state

Terraform có thuộc tính `sensitive` cho input variable và output. Mục đích chính là giảm nguy cơ vô tình hiển thị giá trị trong đầu ra CLI hoặc giao diện. Nó không phải cơ chế mã hóa, không tự tạo quyền truy cập và không bảo đảm giá trị không xuất hiện trong state hoặc plan.

Ví dụ output:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Output được đánh dấu sensitive có thể bị che trong kết quả `terraform output` thông thường. Tuy nhiên, các cách xuất dữ liệu có cấu trúc như `terraform output -json` hoặc việc đọc trực tiếp state có thể tiết lộ giá trị. Người vận hành cần coi các đầu ra JSON, log debug và tệp state là dữ liệu nhạy cảm nếu chúng có thể chứa bí mật.

Một số điểm cần nhớ:

- Đánh dấu biến là `sensitive` không ngăn provider ghi giá trị vào state.
- Đánh dấu output là `sensitive` không biến output thành một secret store.
- `terraform show -json` và `terraform output -json` có thể chứa giá trị nhạy cảm ở dạng có thể đọc được.
- Saved plan có thể chứa giá trị đầu vào, giá trị tính toán và dữ liệu cần để apply; phải bảo vệ nó như state.
- Masking trong log không thay thế việc hạn chế quyền đọc file, artifact và backend.

Vì vậy, chỉ nên đánh dấu `sensitive` như một lớp giảm rủi ro hiển thị. Cần kết hợp với secret manager, backend an toàn, quyền tối thiểu và quy trình xử lý artifact.

## 3. Những nơi bí mật có thể bị lưu hoặc lộ

State không phải nơi duy nhất cần bảo vệ. Một quy trình IaC có thể tạo nhiều bản sao của dữ liệu nhạy cảm:

| Vị trí | Dữ liệu có thể xuất hiện | Rủi ro |
|---|---|---|
| Local state (`terraform.tfstate`) | Thuộc tính tài nguyên, output, secret do provider lưu | Nằm trên máy cá nhân hoặc runner; có thể bị commit nhầm |
| State backup cục bộ | Phiên bản state trước đó | Bản cũ vẫn có thể chứa bí mật đã thay đổi hoặc thu hồi |
| Remote backend | State hiện tại và lịch sử phiên bản | Quyền backend quá rộng hoặc cấu hình lưu trữ yếu |
| Saved plan (`tfplan`) | Giá trị đầu vào và dữ liệu cần cho apply | Có thể bị tải xuống, chia sẻ hoặc lưu artifact quá lâu |
| CLI output và JSON | Output, thuộc tính nhạy cảm hoặc plan đã giải mã | Log pipeline hoặc console có thể công khai cho nhiều người |
| Debug log (`TF_LOG`) | Request, response và dữ liệu provider | Có thể ghi lại payload hoặc thông tin xác thực |
| Tệp biến và shell history | Password, token hoặc tham số `-var` | Lưu trong Git, profile hoặc lịch sử lệnh |
| User data/cloud-init | Script khởi tạo có thể chứa credential | Lưu trên metadata service, state hoặc log của máy |
| Secret manager data source | Giá trị secret đọc về trong lúc plan/apply | Provider có thể ghi giá trị đã đọc vào state |
| Artifact CI/CD | State, plan, output JSON, log và file tạm | Người có quyền tải artifact có thể lấy bí mật |

Một secret được xoay vòng trong secret manager không tự động biến mất khỏi state version cũ, plan cũ, log hoặc artifact đã lưu. Cần quản lý cả vòng đời của các bản sao này.

## 4. Quản lý state backend an toàn

Đối với nhóm làm việc chung, remote backend thường phù hợp hơn việc chia sẻ state cục bộ. Backend cần cung cấp hoặc được cấu hình với các kiểm soát bảo mật phù hợp:

- **Mã hóa khi truyền:** sử dụng kết nối TLS đến backend và dịch vụ lưu trữ.
- **Mã hóa khi lưu:** bật encryption at rest; nếu cần, dùng khóa do tổ chức quản lý và kiểm soát quyền sử dụng khóa.
- **Quyền tối thiểu:** chỉ cấp quyền đọc/ghi state cho nhóm và pipeline thực sự cần.
- **State locking:** ngăn nhiều tiến trình cùng ghi state một cách không phối hợp khi backend hỗ trợ.
- **Versioning và backup:** hỗ trợ khôi phục khi state bị ghi đè hoặc hỏng, đồng thời bảo vệ cả các phiên bản lịch sử.
- **Audit log:** ghi nhận ai hoặc danh tính nào đọc, ghi, xóa hay thay đổi cấu hình backend.
- **Network/access policy:** hạn chế public access và giới hạn đường truy cập theo khả năng nền tảng.
- **Tách môi trường:** dùng state key, backend hoặc account/project riêng theo ranh giới tin cậy.

Ví dụ cấu hình backend S3:

```hcl
terraform {
  backend "s3" {
    bucket       = "company-iac-state"
    key          = "production/application/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    use_lockfile = true
  }
}
```

Đây là cấu hình minh họa; cần dùng phiên bản Terraform và backend hỗ trợ `use_lockfile`. Bucket cần được cấu hình riêng để bật versioning, chặn public access, áp dụng chính sách mã hóa và giới hạn quyền IAM. `encrypt = true` không thay thế các kiểm soát đó. Không nên để credential backend trong mã nguồn; hãy dùng danh tính ngắn hạn hoặc cơ chế xác thực được nền tảng hỗ trợ.

### Vì sao versioning vừa hữu ích vừa cần kiểm soát?

Versioning giúp phục hồi state khi một lần ghi sai hoặc state bị hỏng. Nhưng nó cũng giữ lại bản state cũ, có thể chứa password hoặc token đã bị xoay vòng. Chính sách lưu trữ cần cân bằng khả năng phục hồi với thời hạn lưu dữ liệu nhạy cảm. Quyền xóa phiên bản và quy trình hết hạn cần được giới hạn, kiểm toán và phối hợp với yêu cầu backup của tổ chức.

## 5. Hạn chế đưa bí mật vào cấu hình Terraform

Thiết kế tốt nhất là tránh để Terraform phải nhận hoặc lưu giá trị bí mật nếu có thể. Một số hướng tiếp cận:

1. **Dùng danh tính workload thay cho credential tĩnh:** ứng dụng hoặc máy chủ nhận role/identity phù hợp và truy cập dịch vụ bằng credential ngắn hạn.
2. **Truyền secret reference thay vì secret value:** cấu hình lưu ARN, path hoặc tên bí mật; workload đọc giá trị trực tiếp từ secret manager khi chạy.
3. **Để ứng dụng lấy bí mật lúc runtime:** tránh đọc secret vào Terraform chỉ để truyền tiếp qua resource argument.
4. **Dùng cơ chế cấp phát ngắn hạn:** credential tạm thời giúp giảm thời gian sử dụng nếu bị lộ.
5. **Giảm phạm vi và thời gian tồn tại:** chỉ cấp quyền đọc bí mật cho đúng workload hoặc job và thu hồi khi không còn cần.

Ví dụ, Terraform có thể gắn role cho máy chủ để ứng dụng tự đọc secret khi khởi động:

```hcl
resource "example_workload_identity" "app" {
  name = "orders-app"
}

resource "example_instance" "app" {
  name        = "orders-app"
  identity_id = example_workload_identity.app.id
  secret_ref  = "production/orders/database"
}
```

Các resource trên là tên minh họa, không phải resource của provider cụ thể. Ý tưởng là Terraform quản lý danh tính và tham chiếu bí mật, còn ứng dụng dùng danh tính đó để truy cập secret manager. Nếu provider hoặc ứng dụng cần nhận trực tiếp secret value trong một thuộc tính thông thường, giá trị có thể được lưu trong state và cần được bảo vệ tương ứng.

### Cẩn trọng với data source đọc secret

Một cách dễ gặp là dùng data source để đọc password từ secret manager rồi truyền vào resource:

```hcl
data "example_secret_version" "database" {
  name = "production/orders/database"
}

resource "example_database" "app" {
  name     = "orders"
  password = data.example_secret_version.database.secret_string
}
```

Đánh dấu output của data source hoặc biến liên quan là sensitive không bảo đảm secret value không đi vào state. Nếu provider trả giá trị secret về cho Terraform và resource lưu giá trị đó, state hoặc plan có thể chứa bí mật. Chỉ dùng mẫu này sau khi hiểu rõ hành vi provider; nếu có thể, hãy để workload lấy bí mật trực tiếp khi chạy.

## 6. Ephemeral values và write-only arguments

Các phiên bản Terraform mới và một số provider hỗ trợ cơ chế ephemeral values, ephemeral resources hoặc thuộc tính write-only. Những cơ chế này được thiết kế để xử lý dữ liệu chỉ cần trong quá trình thực thi mà không lưu giá trị vào state hoặc plan theo cách thông thường.

Ví dụ khái niệm:

- Ephemeral input variable có thể nhận một giá trị tạm thời từ môi trường chạy.
- Ephemeral resource có thể cấp dữ liệu chỉ dùng trong một phạm vi thực thi được cho phép.
- Write-only argument cho phép gửi giá trị đến provider mà không yêu cầu lưu lại giá trị đó trong state.

Khả năng sử dụng phụ thuộc vào phiên bản Terraform, loại resource, provider và vị trí biểu thức. Không phải biến hoặc thuộc tính nào cũng có thể dùng ephemeral; Terraform áp dụng các quy tắc để ngăn giá trị tạm thời đi vào vị trí cần lưu bền vững. Hãy kiểm tra tài liệu phiên bản và provider cụ thể trước khi thiết kế dựa trên tính năng này.

Ngay cả khi giá trị không được lưu trong state, vẫn cần bảo vệ nguồn cấp phát, biến môi trường, process memory, log, shell history và hệ thống đích. Ephemeral không thay thế secret manager hoặc kiểm soát quyền truy cập.

## 7. Bảo vệ saved plan và pipeline CI/CD

Saved plan giúp tách bước review khỏi bước apply, nhưng plan file có thể chứa dữ liệu nhạy cảm. Không nên xem `tfplan` là artifact thông thường.

Các kiểm soát cần áp dụng:

- Lưu plan trong artifact store có xác thực và phân quyền chặt.
- Giới hạn người có thể tải hoặc sử dụng plan; chỉ job apply được phê duyệt mới cần quyền đọc.
- Đặt thời hạn lưu ngắn phù hợp với vòng đời phê duyệt và xóa artifact khi không còn cần.
- Gắn plan với commit, môi trường, state và pipeline run cụ thể.
- Không upload plan vào issue, pull request comment hoặc kho chia sẻ công khai.
- Tránh in `terraform show -json`, `terraform output -json` hoặc state vào log pipeline.
- Không bật `TF_LOG=TRACE` trong pipeline thường lệ; nếu cần debug, giới hạn người xem, thời gian và cách lưu log.
- Không truyền secret bằng tham số dòng lệnh nếu có thể xuất hiện trong process list hoặc log.
- Dùng credential ngắn hạn và danh tính riêng cho plan/apply.

Ví dụ các lệnh cơ bản:

```bash
terraform plan -out=tfplan

# Chỉ người được cấp quyền mới được đọc plan đã lưu
terraform show tfplan

# Apply đúng plan đã được review và phê duyệt
terraform apply tfplan
```

Pipeline cần bảo vệ `tfplan` giữa các job và xóa artifact theo chính sách sau khi hoàn tất. Lệnh `terraform show` có thể hiển thị dữ liệu nhạy cảm tùy plan và cách gọi; không nên chuyển toàn bộ đầu ra vào log nếu không cần thiết.

## 8. Quyền truy cập và phân tách nhiệm vụ

State thường chứa đủ thông tin để hiểu cấu trúc hạ tầng và có thể chứa credential. Do đó, quyền đọc state cũng cần được xem là quyền nhạy cảm, không chỉ quyền apply mới quan trọng.

Nên phân tách các vai trò:

| Vai trò | Quyền cần thiết | Kiểm soát |
|---|---|---|
| Developer | Đọc mã và tạo thay đổi; có thể chạy plan trên môi trường được cấp | Không mặc nhiên có quyền đọc state production hoặc secret production |
| Reviewer | Đọc diff, plan đã được bảo vệ và phê duyệt theo phạm vi | Chỉ xem artifact cần thiết; tránh phát tán plan chứa secret |
| CI plan job | Đọc state và truy vấn tài nguyên theo nhu cầu plan | Không có quyền apply nếu quy trình cho phép tách |
| CI apply job | Đọc/ghi state và thay đổi tài nguyên được giao | Protected environment, approval và credential ngắn hạn |
| State administrator | Quản lý backend, khóa, backup và khôi phục | Số người ít, audit đầy đủ, thao tác có kiểm soát |

Tách state theo môi trường giúp giảm phạm vi ảnh hưởng và giới hạn người có thể đọc dữ liệu production. Tuy nhiên, nếu cùng một role có quyền đọc mọi bucket hoặc state key, việc tách key không đủ. Cần kiểm tra quyền backend thực tế và danh tính mà pipeline sử dụng.

## 9. Không commit state, plan hoặc bí mật vào Git

Repository thường chỉ nên chứa mã IaC, module, tệp biến mẫu không nhạy cảm, policy, test và tài liệu. Các tệp sinh ra khi chạy Terraform như state, backup state, thư mục provider cache và saved plan không nên được commit.

Ví dụ `.gitignore`:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
crash.log
*.auto.tfvars
terraform.tfvars
```

Quy tắc ignore cần phù hợp với repository. Một số tệp `.tfvars` không chứa bí mật và được chủ ý quản lý trong Git có thể được commit; nên dùng tệp mẫu như `terraform.tfvars.example` để thể hiện schema. `.terraform.lock.hcl` thường được commit để cố định lựa chọn provider, vì đây không phải state hay file chứa secret theo mục đích sử dụng thông thường.

`.gitignore` chỉ ngăn các tệp chưa được theo dõi bị thêm vào trong những trường hợp thông thường. Nó không xóa tệp đã commit, không ngăn người dùng cố tình force-add và không làm sạch lịch sử Git. Cần dùng secret scanning và quy trình xử lý lộ lọt nếu bí mật từng xuất hiện trong repository.

## 10. Sao lưu, phục hồi và xử lý khi state bị lộ

State là thành phần quan trọng của khả năng quản lý hạ tầng. Khi state bị mất hoặc hỏng, Terraform có thể không còn ánh xạ chính xác giữa mã và tài nguyên thực tế. Vì vậy, backup phải được bảo vệ và có quy trình phục hồi được kiểm tra.

Một quy trình tốt cần:

- Bật versioning hoặc backup theo khả năng backend.
- Mã hóa backup và giới hạn quyền đọc/khôi phục.
- Kiểm tra khả năng phục hồi định kỳ bằng quy trình được kiểm soát.
- Ghi nhận thời điểm, phiên bản và người thực hiện khôi phục.
- Không khôi phục một bản state cũ một cách mù quáng nếu tài nguyên đã thay đổi sau thời điểm backup.
- Xem xét các bản state cũ, plan và log như dữ liệu nhạy cảm trong chính sách lưu giữ.

Nếu nghi ngờ state hoặc plan bị lộ:

1. **Hạn chế truy cập:** thu hồi hoặc tạm khóa danh tính và đường truy cập liên quan; bảo toàn audit log để điều tra.
2. **Xác định dữ liệu có thể lộ:** xem tài nguyên, provider, output và artifact liên quan; không chia sẻ state rộng hơn trong lúc điều tra.
3. **Xoay vòng bí mật:** thu hồi token, password, private key hoặc credential có thể đã xuất hiện; cấp giá trị mới và cập nhật workload.
4. **Kiểm tra hoạt động đáng ngờ:** rà soát audit log của backend, cloud API, secret manager và pipeline.
5. **Xử lý bản sao:** xác định state version, backup, saved plan, log và artifact cần xóa hoặc hết hạn theo quy trình lưu giữ.
6. **Khôi phục trạng thái an toàn:** nếu state bị sửa hoặc hỏng, dùng quy trình backup/restore hoặc thao tác state được kiểm soát; không chỉnh JSON state thủ công khi chưa hiểu hệ quả.
7. **Rà soát nguyên nhân:** điều chỉnh quyền, thời hạn artifact, logging và pipeline để tránh lặp lại.

Xóa giá trị khỏi state hiện tại không tự động xóa các phiên bản cũ, backup hoặc artifact đã tải xuống. Nếu bí mật đã bị lộ, xoay vòng hoặc thu hồi giá trị là bước quan trọng; việc dọn các bản sao phải phối hợp với chính sách retention và khả năng điều tra.

## 11. Danh sách kiểm tra bảo vệ state

- [ ] Đã xác định loại dữ liệu nhạy cảm mà từng resource/provider có thể ghi vào state.
- [ ] Biến và output được đánh dấu `sensitive` khi phù hợp để hạn chế hiển thị.
- [ ] Không coi `sensitive` là cơ chế mã hóa hoặc loại bỏ dữ liệu khỏi state.
- [ ] State được lưu trong backend có TLS, encryption at rest, phân quyền và audit log.
- [ ] State locking được bật nếu backend hỗ trợ và có quy trình xử lý lock.
- [ ] Versioning/backup được bảo vệ, có retention và kiểm tra phục hồi.
- [ ] Quyền đọc state được giới hạn như quyền truy cập dữ liệu nhạy cảm.
- [ ] Saved plan, JSON output và log debug được bảo vệ hoặc không được lưu rộng rãi.
- [ ] Secret được lấy từ secret manager; workload dùng identity và credential ngắn hạn khi có thể.
- [ ] Đã đánh giá liệu data source hoặc resource có ghi secret value vào state hay không.
- [ ] State, plan, secret và file biến nhạy cảm không bị commit vào Git.
- [ ] Có quy trình xoay vòng credential và xử lý khi state/artifact bị lộ.

State giúp IaC quản lý vòng đời tài nguyên, nhưng cũng có thể trở thành nơi tập trung nhiều dữ liệu nhạy cảm. Bảo vệ state đòi hỏi kiểm soát cả nội dung được ghi, backend, quyền đọc/ghi, plan, log, backup và các bản sao lịch sử. Khi bí mật được giữ trong secret manager và chỉ được cấp cho đúng workload lúc cần, còn state được bảo vệ như một kho dữ liệu nhạy cảm, quy trình IaC sẽ an toàn và dễ vận hành hơn.
