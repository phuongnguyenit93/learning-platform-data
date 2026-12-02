# Nhận diện bí mật trong đầu vào, đầu ra, trạng thái và nhật ký

Infrastructure as Code (IaC) mô tả hạ tầng bằng mã và đưa việc tạo, cập nhật tài nguyên vào quy trình có thể kiểm tra. Nhưng quá trình này thường phải sử dụng thông tin xác thực và dữ liệu nhạy cảm: mật khẩu database, API token, private key, client secret, thông tin đăng nhập cloud hoặc chuỗi kết nối. Những giá trị đó có thể đi vào Terraform qua biến, tệp cấu hình, biến môi trường hoặc secret manager; sau đó xuất hiện trong plan, state, output, log và artifact của CI/CD.

**Nhận diện bí mật trong vòng đời IaC là xác định những điểm bí mật được đưa vào, truyền qua, lưu lại hoặc hiển thị ra khỏi công cụ, từ đó kiểm soát đường đi của chúng và giới hạn nơi có thể đọc được.** Việc đánh dấu một biến là `sensitive` giúp che giá trị trong một số đầu ra của Terraform, nhưng không tự loại bỏ giá trị khỏi state hoặc plan. Vì vậy, cần bảo vệ toàn bộ chuỗi dữ liệu, không chỉ nơi nhập secret.

Trong module DEVOPS_IAC_FUNDAMENTALS, quản lý bí mật là một phần của việc tổ chức mã IaC và tích hợp CI/CD an toàn. Mục tiêu là không đưa credential vào mã nguồn, hạn chế việc secret đi qua các kênh có thể bị ghi log, bảo vệ state và plan như dữ liệu nhạy cảm, đồng thời có khả năng phát hiện và xử lý khi bí mật đã bị lộ.

## Bí mật trong IaC là gì?

Bí mật (secret) là dữ liệu cần giới hạn quyền truy cập vì nếu bị lộ, người khác có thể xác thực, truy cập tài nguyên, đọc dữ liệu hoặc thực hiện hành động thay mặt hệ thống.

Các loại thường gặp:

- Mật khẩu database, tài khoản dịch vụ và mật khẩu quản trị.
- API key, access token, refresh token và OAuth client secret.
- Private key, SSH key, signing key và certificate có khóa riêng.
- Cloud access key, service principal secret và credential của service account.
- Chuỗi kết nối có chứa username/password hoặc token.
- Mã khôi phục, bootstrap token, webhook secret và signing secret.
- Giá trị cấu hình nội bộ có thể mở quyền truy cập, chẳng hạn endpoint quản trị hoặc thông tin định danh nhạy cảm.

Không phải mọi dữ liệu nhạy cảm đều là credential. Một số dữ liệu như địa chỉ nội bộ, tên tài khoản, cấu hình mạng hoặc thông tin khách hàng có thể không cho phép đăng nhập nhưng vẫn cần bảo vệ. Quy trình cần phân loại cả secret lẫn dữ liệu nhạy cảm khác, dựa trên tác động nếu bị lộ.

## Bản đồ đường đi của bí mật

Một secret có thể đi qua nhiều lớp trong cùng một lần triển khai:

```mermaid
flowchart TD
    A[Secret source: vault / secret manager / identity] --> B[Input: variable, env, file, provider]
    B --> C[Terraform evaluation]
    C --> D[Plan và plan JSON]
    C --> E[Provider API request]
    D --> F[Apply và state]
    E --> G[Cloud resource hoặc dịch vụ đích]
    F --> H[State backend / version history]
    D --> I[CI artifact và review UI]
    C --> J[CLI, debug log, crash log]
    F --> J
    G --> K[Runtime secret store / workload]
    I --> L[Artifact retention và download]
    H --> M[Backup, restore và audit]
```

Đây là bản đồ khái niệm; một số luồng có thể khác tùy provider, backend và cách pipeline triển khai. Điểm quan trọng là secret không chỉ tồn tại ở nơi lấy vào. Nó có thể được ghi vào state, plan hoặc log trước khi tới tài nguyên đích, và có thể tiếp tục tồn tại trong artifact history hoặc backup sau khi đã xoay vòng.

Khi đánh giá một thiết kế, hãy hỏi:

1. Secret được tạo hoặc lấy từ đâu?
2. Ai và tiến trình nào có thể đọc nó?
3. Secret được truyền qua biến, file, argument hay API nào?
4. Công cụ có ghi giá trị vào plan, state, log hoặc output không?
5. Artifact được lưu ở đâu, trong bao lâu và ai có thể tải xuống?
6. Làm thế nào thu hồi, xoay vòng và xác minh secret đã lộ?

## Bí mật đi vào Terraform qua những kênh nào?

### Giá trị hard-code trong mã

Đặt secret trực tiếp trong HCL là cách rủi ro cao:

```hcl
resource "example_database" "app" {
  username = "application"
  password = "plain-text-password"
}
```

Giá trị có thể đi vào Git history, pull request, code review, bản clone, cache CI, archive hoặc hệ thống sao lưu repository. Xóa dòng đó trong commit mới không loại bỏ giá trị khỏi lịch sử cũ.

Không đặt secret trong:

- Resource argument, local, output hoặc default của variable.
- File `.tf`, `.tfvars`, YAML, JSON hoặc template được commit.
- Comment, ví dụ, test fixture hoặc tài liệu.
- Tag/label của cloud resource, tên resource hoặc URL.
- User data, startup script hay rendered configuration nếu nội dung có thể đọc qua API, metadata hoặc state.

Nếu secret đã được commit, cần coi nó là đã lộ: thu hồi hoặc xoay vòng trước, sau đó xử lý lịch sử Git và artifact theo quy trình incident. Chỉ xóa dòng trong working tree không đủ.

### Tệp biến `.tfvars` và `-var-file`

Tệp biến giúp tách cấu hình theo môi trường, nhưng không tự bảo vệ giá trị. Một tệp như `production.tfvars` có thể chứa mật khẩu hoặc token ở dạng văn bản thuần. Nếu tệp được commit, gửi qua chat hoặc lưu trong artifact không bảo vệ, secret có thể bị truy cập ngoài ý muốn.

Nên:

- Commit tệp biến không nhạy cảm hoặc tệp mẫu chỉ chứa placeholder.
- Đưa tệp chứa secret vào nguồn lưu trữ được bảo vệ và không commit.
- Giới hạn quyền đọc theo môi trường và vai trò.
- Không upload tệp biến production lên artifact dùng chung.
- Xóa file tạm sau khi dùng và tránh lưu bản sao trong thư mục workspace lâu dài.
- Kiểm tra `.gitignore`, nhưng không xem `.gitignore` là cơ chế bảo vệ nếu file đã được track.

Ví dụ tệp mẫu có thể được commit:

```hcl
environment       = "development"
database_username = "application"
# Giá trị secret được cấp từ secret store ở thời điểm chạy.
```

Không đưa mật khẩu thực vào file mẫu hoặc test fixture. Placeholder phải rõ ràng để tránh bị dùng nhầm như credential thật.

### Tham số dòng lệnh

Truyền secret trực tiếp bằng `-var` có thể làm lộ giá trị qua shell history, process listing, log lệnh hoặc hệ thống ghi nhận command:

```bash
terraform apply -var="db_password=real-secret-value"
```

Không dùng cách này cho credential thật trong CI/CD hoặc terminal dùng chung. Nếu công cụ cần biến đầu vào, ưu tiên cơ chế secret injection được nền tảng hỗ trợ, hoặc biến môi trường được bảo vệ. Cũng cần tránh ghi câu lệnh đầy đủ vào log bằng shell tracing.

### Biến môi trường `TF_VAR_...`

Terraform có thể nhận input variable qua biến môi trường có tiền tố `TF_VAR_`:

```powershell
$env:TF_VAR_db_password = $secretValue
terraform plan
```

Hoặc trong shell tương thích POSIX:

```bash
export TF_VAR_db_password="$DB_PASSWORD_FROM_SECRET_STORE"
terraform plan
```

Biến môi trường thường tránh được việc ghi secret trực tiếp vào câu lệnh Terraform, nhưng không phải vùng lưu trữ bí mật tuyệt đối. Tiến trình con có thể kế thừa environment; runner, debug tool hoặc người có quyền trên cùng máy có thể đọc biến; script có thể vô tình in chúng ra log. Cần giới hạn quyền của runner, thời gian tồn tại của biến và không bật chế độ trace khi xử lý secret.

### Credential của provider

Provider thường cần xác thực với cloud API. Không nên nhúng access key hoặc client secret trực tiếp trong provider block. Ưu tiên:

- Workload identity hoặc federation, chẳng hạn OIDC từ CI runner sang cloud role.
- Managed identity hoặc instance/task role khi chạy trong nền tảng cloud.
- Credential ngắn hạn do identity provider cấp.
- Credential chain chuẩn của provider, với nguồn secret được bảo vệ.

Credential tĩnh chỉ nên dùng khi không có cơ chế phù hợp hơn, phải có scope tối thiểu, thời hạn/rotation, audit và quy trình thu hồi. Không dùng cùng một access key cho developer workstation, CI và production service nếu có thể tách danh tính.

## Khai báo variable `sensitive` có tác dụng gì?

Terraform cho phép đánh dấu input variable nhạy cảm:

```hcl
variable "db_password" {
  description = "Mật khẩu ứng dụng dùng để kết nối database"
  type        = string
  sensitive   = true
}
```

Khi giá trị được truyền vào biến này, Terraform sẽ hạn chế hiển thị giá trị trong một số output CLI và thông báo. Điều này giúp giảm nguy cơ vô tình để lộ secret khi xem plan hoặc log thông thường.

Tuy nhiên, `sensitive = true` **không mã hóa giá trị, không ngăn lưu vào state và không bảo vệ mọi đường xuất dữ liệu**. Terraform vẫn cần giá trị để tính toán và có thể ghi nó vào plan hoặc state nếu resource/provider cần lưu thuộc tính đó. Người có quyền đọc state hoặc plan có thể truy xuất dữ liệu nhạy cảm.

Ví dụ sau vẫn lưu giá trị vào resource state nếu provider lưu thuộc tính password:

```hcl
variable "db_password" {
  type      = string
  sensitive = true
}

resource "example_database_user" "app" {
  username = "application"
  password = var.db_password
}
```

Đánh dấu sensitive là một lớp che hiển thị, không phải giải pháp lưu trữ secret. Cần kết hợp backend được bảo vệ, quyền đọc state tối thiểu, quản lý plan artifact và cách cấp secret phù hợp.

## Bí mật trong output và kết quả lệnh

Output có thể vô tình đưa secret ra khỏi module hoặc pipeline:

```hcl
output "database_password" {
  value     = var.db_password
  sensitive = true
}
```

Đánh dấu output là `sensitive` giúp hạn chế hiển thị giá trị trong output thông thường. Nhưng giá trị vẫn có thể nằm trong state. Một số cách truy xuất output có chủ đích như `terraform output -raw` hoặc `terraform output -json` có thể hiển thị giá trị nhạy cảm ở dạng rõ. Vì vậy, không tạo output secret nếu consumer có thể lấy secret trực tiếp từ secret manager hoặc runtime identity.

Các lệnh sau cần được coi là có thể tiết lộ dữ liệu nhạy cảm:

- `terraform output -raw` và `terraform output -json`.
- `terraform state show` và `terraform state pull`.
- `terraform show -json` trên plan hoặc state.
- `terraform console` khi biểu thức truy cập secret.
- Các script tự in object/resource hoặc biến môi trường.

Chỉ chạy các lệnh này trong môi trường được bảo vệ, với người có nhu cầu truy cập rõ ràng. Không copy output thô vào ticket, chat, pull request hoặc log chung.

Thiết kế tốt thường chỉ export thông tin không bí mật như hostname, resource ID hoặc endpoint. Ứng dụng lấy password/token ở runtime bằng identity và secret manager thay vì nhận secret qua Terraform output.

## Bí mật trong Terraform state

Terraform state lưu binding giữa resource address và remote resource cùng các thuộc tính cần thiết để quản lý. Nếu một resource có thuộc tính password, token hoặc credential, giá trị đó có thể được ghi vào state ngay cả khi variable hoặc output được đánh dấu `sensitive`.

Ví dụ, một resource có thể cần password để tạo user hoặc database. Terraform cần lưu trạng thái thuộc tính theo schema provider để theo dõi resource. Việc che giá trị trên terminal không đồng nghĩa với việc state không chứa nó.

### Vì sao state phải được bảo vệ?

Người có thể đọc state có thể thu được:

- Giá trị secret được lưu trong thuộc tính resource hoặc data source.
- Tên tài nguyên, account, network, endpoint và topology nội bộ.
- Định danh user, role, bucket, database và các quan hệ dependency.
- Một số giá trị cấu hình mà tổ chức không muốn công khai.

State file cục bộ, remote backend, state version, backup, cache và bản sao được tải về đều là bề mặt rủi ro. Không commit state vào Git và không đính kèm state vào ticket hay artifact công khai.

### Kiểm soát backend state

Một backend an toàn cần có các biện pháp phù hợp:

- Mã hóa khi lưu và khi truyền.
- RBAC/IAM giới hạn quyền đọc và ghi theo workspace/environment.
- State locking để tránh ghi đồng thời và corruption.
- Versioning hoặc backup để phục hồi khi state bị ghi sai.
- Audit log ghi nhận ai truy cập hoặc thay đổi state.
- Tách state production khỏi development và sandbox.
- Giới hạn thời gian lưu bản sao và xử lý an toàn khi decommission.
- Hạn chế quyền download state; cấp quyền theo nhu cầu thực tế.

Không phải backend nào cũng cung cấp cùng mức bảo vệ mặc định. Cần xác minh cấu hình encryption, identity, locking, versioning và audit của backend đang dùng. Việc dùng remote backend tự nó không chứng minh state đã được bảo vệ đầy đủ.

### State backup và bản sao cũ

Xoay vòng secret trong cloud không tự loại bỏ giá trị cũ khỏi state history hoặc backup. Nếu state version cũ chứa credential đã bị thu hồi, nó vẫn là dữ liệu nhạy cảm và cần quyền truy cập được kiểm soát. Chính sách lưu trữ cần cân bằng yêu cầu khôi phục state với thời hạn giữ dữ liệu nhạy cảm.

Khi state bị lộ, cần đánh giá cả phiên bản hiện tại, state history, backup và các bản state đã tải về. Không chỉ xóa file mới nhất rồi coi sự cố đã được xử lý.

## Bí mật trong plan và plan JSON

Terraform plan có thể chứa các giá trị trước và sau thay đổi, kể cả giá trị nhạy cảm. Một số giá trị được che trong terminal nhưng vẫn có thể tồn tại trong file plan hoặc JSON biểu diễn plan.

Các lệnh thường gặp:

```bash
terraform plan -out=tfplan
terraform show -json tfplan > tfplan.json
```

`tfplan` và `tfplan.json` phải được coi là artifact nhạy cảm. Chúng có thể chứa secret, định danh hạ tầng, cấu hình bảo mật hoặc dữ liệu không nên chia sẻ rộng. Không commit các file này, không upload lên artifact store công khai và không đính kèm nguyên bản vào pull request.

Nếu pipeline cần lưu plan để reviewer kiểm tra và apply sau đó:

- Lưu trong artifact store có quyền truy cập giới hạn theo repository, environment và job.
- Mã hóa khi lưu và khi truyền.
- Đặt thời hạn ngắn và xóa sau khi hoàn tất deployment hoặc hết hạn.
- Gắn artifact với commit SHA, workspace, backend, provider và environment.
- Không cho job hoặc người không liên quan tải plan production.
- Chỉ tạo bản tóm tắt đã lọc cho phần review thông thường.
- Không dùng plan cũ sau khi state hoặc input thay đổi; tạo plan mới và chạy kiểm tra lại.

Plan JSON hữu ích cho policy engine, nhưng parser không nên ghi toàn bộ object vào log khi policy thất bại. Chỉ xuất resource address, policy ID và thông điệp đã loại bỏ secret.

## Bí mật trong nhật ký và chẩn đoán

Nhật ký giúp điều tra lỗi nhưng cũng là một trong những nơi secret dễ bị sao chép ra ngoài nhất.

Các nguồn log cần xem xét:

- Output của Terraform trong terminal và CI job.
- Debug/trace log từ Terraform core hoặc provider.
- Shell tracing như `set -x` hoặc PowerShell transcript.
- Script wrapper in biến, command hoặc request payload.
- Provider/API error có kèm request detail.
- Crash log, stack trace và temporary file.
- Log của secret injection action, runner hoặc remote execution platform.
- Log từ ứng dụng hoặc service được cấu hình qua user data/template.

### Terraform debug log

Terraform có các biến môi trường điều khiển log như `TF_LOG` và `TF_LOG_PATH`. Mức debug/trace có thể ghi chi tiết quá trình đánh giá, request hoặc dữ liệu provider xử lý. Không bật log chi tiết trong pipeline production theo mặc định.

Nếu cần debug:

1. Dùng môi trường thử nghiệm và dữ liệu không nhạy cảm nếu có thể.
2. Giới hạn thời gian bật debug.
3. Giới hạn người có thể đọc file log.
4. Không upload log nguyên bản vào hệ thống ticket công khai.
5. Kiểm tra và redaction trước khi chia sẻ.
6. Xóa log tạm sau khi điều tra theo retention policy.

Không dựa hoàn toàn vào masking của CI. Masking thường chỉ thay thế một số chuỗi đã đăng ký; secret bị encode, cắt đoạn, biến đổi hoặc xuất hiện trong cấu trúc khác có thể không được che.

### Shell tracing và command logging

`set -x` có thể in lệnh sau khi biến đã được mở rộng. Nếu một script chứa lệnh gọi công cụ với secret trong argument, shell trace có thể ghi giá trị ra log. PowerShell transcript hoặc logging của terminal cũng có thể lưu nội dung lệnh.

Không bật tracing quanh đoạn nhận hoặc truyền secret. Nếu cần bật tracing cho phần khác, tắt nó trước khi thao tác nhạy cảm và tránh dùng command line chứa giá trị bí mật.

## Secret manager và identity federation

Secret manager tập trung việc lưu, phân quyền, audit và xoay vòng credential. Ví dụ gồm AWS Secrets Manager, AWS Systems Manager Parameter Store (SecureString), Azure Key Vault, Google Secret Manager và HashiCorp Vault.

Mô hình tốt thường là:

1. CI runner xác thực bằng workload identity hoặc OIDC federation.
2. Identity chỉ được phép đọc đúng secret cần thiết trong thời gian chạy.
3. Secret được cấp trực tiếp vào tiến trình cần dùng, với thời gian tồn tại ngắn.
4. Ứng dụng lấy secret runtime từ secret manager bằng identity riêng.
5. Secret không được ghi ra output, state, log hoặc artifact nếu không cần.

### Đọc secret qua Terraform data source

Terraform có thể đọc một secret từ secret manager qua data source. Tuy nhiên, nếu data source trả về giá trị secret và Terraform dùng nó trong resource argument, giá trị có thể được ghi vào plan hoặc state theo schema provider. Đặt data source hoặc biến là `sensitive` chủ yếu kiểm soát hiển thị; nó không bảo đảm secret không được lưu.

Vì vậy, trước khi dùng data source để lấy password, hãy kiểm tra:

- Provider có lưu giá trị vào state không?
- Resource đích có thuộc tính write-only hoặc cơ chế không lưu giá trị không?
- Secret có thể được ứng dụng lấy trực tiếp lúc runtime không?
- Terraform có thực sự cần đọc nội dung secret hay chỉ cần tham chiếu ARN/name/version?

Trong nhiều kiến trúc, IaC chỉ nên tạo secret container, policy và quyền truy cập; ứng dụng dùng workload identity để lấy giá trị tại runtime. Cách này tránh đưa secret value qua Terraform nếu không cần thiết.

### Dynamic secret và credential ngắn hạn

Dynamic secret được tạo theo yêu cầu và có thời hạn, ví dụ database credential cấp riêng cho một workload. Credential ngắn hạn giảm thời gian có thể bị lạm dụng nếu bị lộ. Tuy nhiên, vẫn cần kiểm soát nơi nó được cấp, cache, log và thu hồi.

Không nên lưu credential động vào state chỉ vì nó được tạo tự động. Nếu Terraform tạo credential và provider lưu giá trị trong state, vòng đời ngắn không làm state bớt nhạy cảm. Hãy ưu tiên cơ chế identity/runtime hoặc tính năng ephemeral/write-only phù hợp.

## Ephemeral values và write-only arguments

Một số phiên bản Terraform và provider hỗ trợ giá trị ephemeral hoặc write-only argument. Những cơ chế này được thiết kế để truyền dữ liệu nhạy cảm qua một số bước mà không lưu giá trị vào state hoặc plan như thuộc tính thông thường.

Ví dụ khái niệm về ephemeral input variable:

```hcl
variable "bootstrap_token" {
  type      = string
  sensitive = true
  ephemeral = true
}
```

`sensitive` kiểm soát hiển thị; `ephemeral` giới hạn việc lưu giá trị trong những ngữ cảnh Terraform hỗ trợ. Ephemeral value không thể được dùng tùy ý ở mọi biểu thức hoặc resource argument. Nó chỉ hợp lệ trong các vị trí và luồng được Terraform cho phép.

Một provider có thể cung cấp write-only argument cho một số resource. Khi đó, Terraform gửi giá trị tới API nhưng không đọc lại hoặc lưu giá trị như thuộc tính thông thường. Khả năng này phụ thuộc provider và resource schema. Trước khi dựa vào nó, cần xác minh phiên bản Terraform/provider, tài liệu resource và kiểm thử plan/state để chắc rằng secret không bị lưu ở nơi không mong muốn.

Không giả định rằng thêm `ephemeral = true` hoặc `sensitive = true` vào một biến sẽ tự làm mọi giá trị truyền qua nó biến mất khỏi state. Phải kiểm tra toàn bộ đường sử dụng và giới hạn của tính năng.

## Bí mật trong file được render và user data

IaC có thể dùng `templatefile`, `local_file`, `cloud-init`, user data hoặc resource argument để tạo file cấu hình. Nếu template chứa secret, giá trị sau khi render có thể xuất hiện trong plan/state hoặc được ghi vào máy đích.

Ví dụ nguy cơ:

```hcl
locals {
  rendered_config = templatefile("${path.module}/app.conf.tftpl", {
    database_password = var.db_password
  })
}
```

Nếu `rendered_config` được truyền vào resource argument, lưu vào local file hoặc user data, cần xác định provider và resource có lưu nội dung đó ở đâu. User data thường có thể được đọc qua API hoặc metadata service tùy nền tảng và cấu hình; không dùng nó làm kho bí mật mặc định.

Ưu tiên để workload nhận identity rồi lấy secret runtime từ secret manager. Nếu bắt buộc phải render secret vào file, dùng cơ chế bảo vệ filesystem, quyền truy cập, encryption, không log nội dung, giới hạn retention và xóa file tạm sau khi dùng.

## Kiểm soát secret trong CI/CD

Pipeline cần bảo vệ bí mật từ lúc lấy tới lúc tiến trình kết thúc.

Các biện pháp quan trọng:

- Dùng OIDC/workload identity thay vì access key dài hạn khi nền tảng hỗ trợ.
- Tách identity cho plan, apply, scanner và runtime workload.
- Cấp quyền theo môi trường và secret cụ thể; không dùng một secret chung toàn tổ chức.
- Chỉ inject secret vào job cần sử dụng, không đặt ở cấp workflow/repository rộng nếu không cần.
- Không truyền secret qua command argument hoặc ghi trong YAML workflow.
- Tắt shell tracing và không echo biến môi trường.
- Dùng masking như lớp giảm rủi ro phụ, không coi đó là biện pháp bảo vệ duy nhất.
- Bảo vệ plan/state artifact và giới hạn download.
- Không chạy code từ pull request không tin cậy với credential production.
- Xóa biến, file tạm và credential sau khi job kết thúc.
- Lưu audit về identity, secret version hoặc secret reference được sử dụng mà không ghi giá trị.

### Phân tách quyền plan và apply

Plan thường cần đọc state và truy vấn provider; apply cần quyền thay đổi tài nguyên. Không nhất thiết cấp quyền apply cho mọi job có thể đọc mã. Tách identity giúp giảm tác động nếu một bước lint, test hoặc pull request từ nguồn không tin cậy bị khai thác.

Với production, có thể yêu cầu approval trước khi job apply lấy credential có quyền ghi. Credential chỉ nên được cấp sau khi plan đã được review và policy checks đạt.

### Không để secret trong log của pipeline

Ví dụ các thao tác cần tránh:

```bash
echo "$DB_PASSWORD"
env
printenv
set -x
terraform apply -var="db_password=$DB_PASSWORD"
```

Các lệnh trên có thể ghi secret hoặc môi trường chứa secret vào log, shell history hay process information. Hãy chỉ log trạng thái như `secret retrieved` hoặc secret version/reference đã được làm sạch, không log giá trị.

## Phát hiện secret trước khi merge

Secret scanning nên chạy ở nhiều lớp:

- Pre-commit hook trên máy phát triển để phát hiện sớm.
- Pull request scanner để chặn secret mới trước khi merge.
- Repository scanning định kỳ để phát hiện secret cũ hoặc bị bỏ sót.
- CI log/artifact scanning theo chính sách bảo mật.
- Kiểm tra Terraform files, `.tfvars`, YAML, JSON, template, shell script và workflow.
- Quét Git history khi có nghi ngờ secret từng được commit.

Các công cụ thường dùng gồm GitHub secret scanning, Gitleaks, TruffleHog và scanner tích hợp trong nền tảng DevSecOps. Cần cấu hình rule, allowlist và phạm vi scan phù hợp. Allowlist quá rộng có thể làm bỏ lọt credential thật; mọi ngoại lệ nên có lý do và owner.

Secret scanner có thể tạo false positive. Người review cần xác minh an toàn mà không copy giá trị bị nghi ngờ vào comment hoặc ticket. Nếu có khả năng là secret thật, xử lý như một sự cố tiềm ẩn cho tới khi chứng minh ngược lại.

### Ngăn commit nhầm bằng `.gitignore`

Ví dụ:

```gitignore
*.tfstate
*.tfstate.*
*.tfplan
*.tfplan.*
*.tfvars
*.auto.tfvars
crash.log
```

Danh sách này chỉ là ví dụ cần điều chỉnh theo repository. Một số tệp biến không nhạy cảm có thể được commit nếu chính sách cho phép; tệp chứa secret phải được bảo vệ riêng. `.gitignore` chỉ ngăn Git thêm file chưa được track theo cách thông thường. Nó không xóa file đã commit khỏi lịch sử và không thay thế secret scanning.

## Khi phát hiện bí mật bị lộ

Nếu secret xuất hiện trong Git, plan, state, log hoặc artifact, hãy coi credential đó có thể đã bị truy cập. Xóa giá trị khỏi màn hình hoặc commit mới không thu hồi quyền mà secret cấp.

Quy trình phản ứng:

1. **Xác định loại và phạm vi:** secret nào, thuộc account/service nào, xuất hiện ở file, commit, state, plan, log hay artifact nào.
2. **Đánh giá quyền:** xác định hành động mà secret có thể thực hiện, thời điểm lộ và nhóm/người có thể truy cập vị trí chứa nó.
3. **Thu hồi hoặc xoay vòng:** disable token/key cũ, tạo credential mới và cập nhật workload theo quy trình được kiểm soát.
4. **Xác minh:** kiểm tra credential cũ không còn hoạt động và ứng dụng dùng credential mới bình thường.
5. **Dọn nơi lưu:** hạn chế quyền truy cập và xử lý Git history, state versions, plan artifacts, logs, cache và bản sao theo quy trình incident.
6. **Tìm dấu hiệu lạm dụng:** kiểm tra audit log, API activity, đăng nhập bất thường và thay đổi tài nguyên.
7. **Ngăn tái diễn:** sửa nguồn cấp secret, quyền, pipeline, scanner hoặc logging gây ra sự cố.
8. **Lưu bằng chứng:** ghi thời gian, owner, quyết định, phạm vi, credential version và kết quả mà không lưu lại secret thô.

Ưu tiên thu hồi/rotation trước khi dọn lịch sử. Nếu xóa file hoặc rewrite Git history nhưng credential cũ vẫn hoạt động, nguy cơ vẫn còn. Nếu secret nằm trong state backup hoặc artifact retention, cần xử lý theo quy trình lưu trữ và quyền truy cập của hệ thống đó.

## Ví dụ: cung cấp mật khẩu database mà không đưa vào repository

Giả sử ứng dụng cần mật khẩu database trong lúc triển khai. Một cách dễ mắc lỗi là đặt password trong `production.tfvars`, commit nhầm file hoặc truyền bằng `-var` trong lệnh CI.

Một thiết kế tốt hơn:

1. IaC tạo database, secret container và policy cho workload identity.
2. CI xác thực với cloud bằng OIDC/workload identity, không dùng access key dài hạn.
3. Pipeline chỉ truyền secret reference hoặc metadata cần thiết; không in secret ra log.
4. Workload runtime dùng service identity để đọc password từ secret manager.
5. Ứng dụng giữ secret trong bộ nhớ theo nhu cầu và không ghi vào log.
6. Rotation được thực hiện tại secret manager và database theo quy trình phối hợp; workload nhận version mới.
7. Terraform state chỉ lưu các thuộc tính quản lý cần thiết và secret reference nếu phù hợp, không lưu password value khi kiến trúc/provider cho phép.

Nếu provider/resource bắt buộc Terraform phải gửi password để tạo user và lưu giá trị trong state, cần thừa nhận state là nơi chứa secret. Khi đó, bảo vệ backend, plan, quyền đọc và history là bắt buộc; cân nhắc provider/resource có write-only argument hoặc cơ chế bootstrap runtime khác nếu phù hợp.

## Checklist rà soát đầu vào, đầu ra, state và log

Trước khi đưa module hoặc pipeline vào production, hãy kiểm tra:

**Đầu vào**

- Không có secret hard-code trong HCL, `.tfvars`, YAML, JSON, template hoặc workflow.
- Không truyền secret qua command argument hoặc shell history.
- Biến nhạy cảm được đánh dấu `sensitive` để giảm hiển thị ngoài ý muốn.
- Credential provider dùng identity federation/credential chain phù hợp và quyền tối thiểu.
- Secret được lấy từ nguồn được quản lý, có owner, rotation và audit.

**Đầu ra và artifact**

- Không tạo output secret nếu consumer có thể lấy từ secret manager.
- Output nhạy cảm được đánh dấu và quyền truy cập được kiểm soát.
- Plan, plan JSON và artifact được mã hóa, giới hạn người đọc và có retention.
- Không công khai state, plan, output thô hoặc file render có secret.
- Không dùng plan cũ sau khi đầu vào hoặc state thay đổi.

**State và backend**

- Remote state được mã hóa khi lưu/truyền.
- IAM/RBAC giới hạn quyền đọc, ghi và tải state.
- Locking, versioning, backup và audit được cấu hình.
- State tách theo môi trường và không commit vào Git.
- Có quy trình xử lý state version/backup nếu secret đã bị lộ.

**Nhật ký và CI/CD**

- Không echo secret, dump environment hoặc bật shell tracing quanh thao tác nhạy cảm.
- Không bật Terraform debug/trace log trong pipeline thường lệ.
- Log và crash artifact có quyền truy cập, retention và redaction phù hợp.
- Scanner chạy trên source, PR và Git history khi cần.
- Pull request không tin cậy không nhận credential production.
- Job plan/apply dùng identity riêng và chỉ nhận quyền cần thiết.

**Rotation và incident**

- Có owner và quy trình thu hồi/rotation cho từng loại credential.
- Có thể xác định secret reference/version được dùng mà không log giá trị.
- Có quy trình kiểm tra Git history, state history, plan artifact và log khi lộ secret.
- Có cách xác minh credential cũ đã bị vô hiệu hóa và workload mới hoạt động.

## Những sai lầm thường gặp

- **Nghĩ `sensitive = true` loại bỏ secret khỏi state:** nó chủ yếu che hiển thị; state/plan vẫn có thể chứa giá trị.
- **Lấy secret từ manager bằng data source rồi coi như an toàn:** giá trị đọc vào Terraform có thể đi vào state hoặc plan. Kiểm tra schema và cân nhắc runtime retrieval.
- **Đưa secret vào `.tfvars` rồi chỉ thêm `.gitignore`:** file đã track hoặc commit vẫn nằm trong history. Dùng secret store và scanning.
- **Truyền password qua `-var`:** có thể lộ trong history, process list và log. Dùng injection an toàn hơn.
- **Tin rằng CI masking bảo vệ mọi trường hợp:** giá trị bị encode, biến đổi hoặc chia nhỏ có thể không được mask. Không in secret ngay từ đầu.
- **Bật `TF_LOG=TRACE` trong production để điều tra:** log chi tiết có thể chứa dữ liệu nhạy cảm. Chỉ debug có giới hạn và kiểm tra trước khi chia sẻ.
- **Xuất secret qua output để module khác dùng:** output có thể lưu trong state. Ưu tiên secret manager hoặc identity runtime.
- **Chia sẻ plan/state để review thuận tiện:** artifact có thể chứa secret và topology nội bộ. Cấp quyền giới hạn và tạo summary đã lọc.
- **Xóa secret khỏi commit mới rồi coi sự cố kết thúc:** credential cũ vẫn hoạt động và lịch sử vẫn có bản sao. Thu hồi/rotation trước, rồi xử lý artifact.
- **Dùng chung một credential cho nhiều job/team:** khó giới hạn tác động và truy vết. Tách identity, scope và vòng đời.
- **Coi dynamic secret là không nhạy cảm:** nếu bị lưu vào state hoặc log, nó vẫn có thể bị lạm dụng trong thời gian còn hiệu lực. Bảo vệ toàn bộ đường đi.
- **Đưa secret vào user data hoặc rendered file mà không đánh giá nơi lưu:** nội dung có thể đọc qua API, metadata, filesystem hoặc state. Ưu tiên runtime retrieval.

## Kết luận

Bí mật trong IaC có thể đi vào qua mã, tệp biến, tham số dòng lệnh, biến môi trường, provider hoặc secret manager; sau đó có thể xuất hiện trong output, plan, state, file được render và nhật ký. Đánh dấu `sensitive` giúp giảm hiển thị ngoài ý muốn nhưng không thay thế việc bảo vệ dữ liệu lưu trữ. State và plan phải được coi là artifact nhạy cảm, còn log/debug cần được giới hạn và kiểm tra.

Thiết kế an toàn bắt đầu bằng việc dùng identity ngắn hạn và secret manager, tránh hard-code hoặc truyền secret qua command line, hạn chế Terraform phải đọc giá trị nếu workload có thể lấy secret runtime, và kiểm tra hỗ trợ ephemeral/write-only khi phù hợp. Kết hợp quyền tối thiểu, backend được bảo vệ, artifact retention, secret scanning, rotation và quy trình incident sẽ giúp nhóm kiểm soát đường đi của bí mật trong toàn bộ vòng đời IaC.
