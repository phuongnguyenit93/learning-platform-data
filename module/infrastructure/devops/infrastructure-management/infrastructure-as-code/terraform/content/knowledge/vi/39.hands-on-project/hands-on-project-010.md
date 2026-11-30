# Mô phỏng apply thất bại, khóa còn sót và phục hồi từ state đã sao lưu

## Mục tiêu thực hành

Trong bài thực hành này, bạn dựng một môi trường Terraform cục bộ để mô phỏng ba tình huống thường gặp khi vận hành hạ tầng:

- Một lần `terraform apply` tạo được một số resource rồi thất bại ở một bước sau đó.
- Một lần chạy khác không thể lấy state lock vì một tiến trình đang giữ khóa; từ đó phân biệt khóa đang hoạt động với khóa bị bỏ lại sau sự cố.
- State bị mất hoặc cần khôi phục từ bản sao lưu, sau đó phải xác minh Terraform tiếp tục quản lý đúng resource.

Sau bài, bạn có thể đọc log, kiểm tra resource address trong state, xác minh lock metadata, chọn cách xử lý khóa và phục hồi state có kiểm soát. Bài lab dùng `terraform_data` và local backend để tránh tạo tài nguyên đám mây hoặc phát sinh chi phí. Các lệnh và thao tác đều thực hiện trong thư mục lab riêng.

## Bối cảnh và nguyên tắc an toàn

Terraform thực hiện các thao tác theo dependency graph. Những resource độc lập có thể chạy song song; resource phụ thuộc phải chờ các bước trước hoàn tất. Khi một thao tác thất bại, các thao tác đã hoàn thành có thể vẫn tồn tại và được ghi vào state. Terraform không cung cấp một giao dịch nguyên tử bao trùm mọi API nhà cung cấp, vì vậy không được giả định một lần apply lỗi đã tự hoàn tác toàn bộ thay đổi.

State lock bảo vệ state khỏi nhiều tiến trình cùng ghi đồng thời. Nếu một tiến trình vẫn đang chạy, lỗi lock là tín hiệu cần chờ hoặc phối hợp với tiến trình đó. Nếu tiến trình kết thúc bất thường và backend còn giữ lock record, cần xác minh chủ sở hữu trước khi gỡ khóa. `force-unlock` không phải lệnh dọn dẹp thường kỳ.

State backup lưu thông tin Terraform dùng để liên kết resource address với đối tượng được quản lý. Nó không phải backup dữ liệu ứng dụng. Trong bài lab, resource là `terraform_data` nên state có thể được khôi phục mà không tác động đến máy chủ, database hay volume thật. Khi làm việc với backend production, state có thể chứa dữ liệu nhạy cảm và việc ghi đè state sai có thể làm Terraform mất liên kết với tài nguyên đang tồn tại.

Giữ toàn bộ bài thực hành trong một thư mục mới, không trỏ backend tới workspace hoặc state thật. Không dùng credential cloud trong lab. Không xóa lock file thủ công và không dùng `-lock=false` để né khóa.

## Chuẩn bị thư mục lab

Tạo thư mục `terraform-recovery-lab` và mở terminal tại thư mục đó. Ví dụ PowerShell trên Windows:

```powershell
New-Item -ItemType Directory -Force state, state-backups, quarantine | Out-Null
```

Trên Linux hoặc macOS:

```bash
mkdir -p state state-backups quarantine
```

Tạo file `.gitignore` để tránh commit state, plan và dữ liệu làm việc:

```gitignore
.terraform/
*.tfstate
*.tfstate.*
*.tfplan
state/
state-backups/
quarantine/
```

State và plan file có thể chứa thông tin nhạy cảm. Thư mục backup phải có quyền truy cập hạn chế, được mã hóa theo chính sách máy làm việc và không được tải lên repository công khai.

## Tạo cấu hình mô phỏng

Tạo file `main.tf` với nội dung sau. Cấu hình dùng local backend và các resource `terraform_data` có sẵn trong Terraform 1.4 trở lên.

```hcl
terraform {
  required_version = ">= 1.4.0"

  backend "local" {
    path = "state/terraform.tfstate"
  }
}

variable "simulate_failure" {
  description = "Khi true, bước kiểm tra chủ động trả mã lỗi để mô phỏng apply thất bại"
  type        = bool
  default     = true
}

variable "lock_demo_token" {
  description = "Đổi token để buộc chạy lại resource minh họa giữ khóa"
  type        = string
  default     = "initial"
}

variable "lock_demo_seconds" {
  description = "Thời gian giữ tiến trình apply trong phần minh họa lock"
  type        = number
  default     = 0

  validation {
    condition     = var.lock_demo_seconds >= 0 && var.lock_demo_seconds <= 120
    error_message = "lock_demo_seconds phải nằm trong khoảng 0 đến 120."
  }
}

resource "terraform_data" "foundation" {
  input = {
    layer = "foundation"
  }
}

resource "terraform_data" "network" {
  input = {
    layer = "network"
  }

  depends_on = [terraform_data.foundation]
}

resource "terraform_data" "failure_point" {
  input = {
    simulate_failure = var.simulate_failure
  }

  depends_on = [terraform_data.network]

  provisioner "local-exec" {
    command     = var.simulate_failure ? "exit 1" : "Write-Output 'recovery-step-ok'"
    interpreter = ["PowerShell", "-NoProfile", "-Command"]
  }
}

resource "terraform_data" "application" {
  input = {
    layer = "application"
  }

  depends_on = [terraform_data.failure_point]
}

resource "terraform_data" "lock_demo" {
  triggers_replace = var.lock_demo_token

  depends_on = [terraform_data.application]

  provisioner "local-exec" {
    command     = "Start-Sleep -Seconds ${var.lock_demo_seconds}"
    interpreter = ["PowerShell", "-NoProfile", "-Command"]
  }
}
```

Resource `failure_point` có create-time provisioner trả mã lỗi khi `simulate_failure=true`. Đây là cách tạo lỗi có chủ đích trong môi trường lab; provisioner không phải lựa chọn mặc định để triển khai ứng dụng thật. Vì `application` phụ thuộc vào `failure_point`, Terraform không thể tạo application trước khi bước kiểm tra thành công. `lock_demo` phụ thuộc application để phần minh họa khóa chỉ chạy sau khi chuỗi chính đã hoàn tất.

Nếu dùng Linux hoặc macOS, thay phần provisioner của `failure_point` bằng:

```hcl
provisioner "local-exec" {
  command     = var.simulate_failure ? "exit 1" : "echo recovery-step-ok"
  interpreter = ["/bin/sh", "-c"]
}
```

Và thay provisioner của `lock_demo` bằng:

```hcl
provisioner "local-exec" {
  command     = "sleep ${var.lock_demo_seconds}"
  interpreter = ["/bin/sh", "-c"]
}
```

Không trộn hai loại interpreter trong cùng lần chạy. Chọn cấu hình phù hợp với hệ điều hành của runner.

Khởi tạo backend:

```powershell
terraform init
```

Kiểm tra phiên bản Terraform và cấu hình:

```powershell
terraform version
terraform validate
```

Backend `local` lưu state trong `state/terraform.tfstate`. Bài lab không cần provider cloud. Nếu Terraform không nhận diện `terraform_data`, kiểm tra phiên bản CLI đã đạt yêu cầu trước khi tiếp tục.

## Phần 1: mô phỏng apply thất bại một phần

Giữ `simulate_failure=true` như giá trị mặc định. Tạo plan:

```powershell
terraform plan -out=partial-failure.tfplan
terraform show partial-failure.tfplan
```

Quan sát dependency graph trong plan: `foundation` đứng trước `network`, sau đó đến `failure_point`; `application` và `lock_demo` phụ thuộc các bước trước. Plan sẽ hiển thị các resource dự kiến được tạo. Không cần thêm `-target` vì mục tiêu là quan sát thứ tự tự nhiên của graph.

Áp dụng plan:

```powershell
terraform apply partial-failure.tfplan
```

**Kết quả dự kiến**

Provisioner của `failure_point` trả mã thoát khác 0. Terraform báo apply thất bại. Các resource đã tạo thành công trước đó có thể vẫn ở trong state; resource có create-time provisioner thất bại thường bị đánh dấu tainted để Terraform thử tạo lại ở lần sau. Resource `application` và `lock_demo` chưa được tạo vì phụ thuộc chưa hoàn thành.

Đọc trạng thái sau lỗi:

```powershell
terraform state list
terraform state show terraform_data.foundation
terraform state show terraform_data.network
terraform state show terraform_data.failure_point
terraform show
```

Ghi lại những điều quan sát được:

- Resource address nào đã xuất hiện trong state?
- Resource nào có trạng thái tainted?
- `application` và `lock_demo` đã được tạo chưa?
- Log chỉ ra bước nào thất bại và mã thoát nào được trả về?

Không kết luận rằng toàn bộ lần apply đã rollback. Đối chiếu state với log của lần chạy. Trong lab này, `terraform_data` không tạo hạ tầng từ xa nên không có tài nguyên cloud cần tìm trên console.

### Khôi phục nguyên nhân và chạy lại

Đổi biến `simulate_failure` thành false. Tạo plan mới, không tái sử dụng plan cũ:

```powershell
terraform plan -var="simulate_failure=false" -out=recovery.tfplan
terraform show recovery.tfplan
```

Plan mới sẽ xử lý resource `failure_point` bị taint và tiếp tục tạo `application`, sau đó `lock_demo`. Đọc các hành động create/update/delete/replace trước khi apply.

```powershell
terraform apply recovery.tfplan
```

Xác minh:

```powershell
terraform state list
terraform plan -var="simulate_failure=false"
```

Sau khi apply thành công, cả năm resource dự kiến đều có trong state và plan tiếp theo không còn thay đổi ngoài dự kiến. Nếu resource bị thay thế hoặc plan vẫn có hành động khác, đọc diff và trạng thái taint trước khi tiếp tục.

## Phần 2: quan sát state lock khi có tiến trình đang chạy

Local backend hỗ trợ khóa state. Ta sẽ làm cho một lần apply giữ khóa trong 45 giây bằng cách thay `lock_demo_token`, khiến resource `terraform_data.lock_demo` được thay thế và provisioner chạy lại.

Mở hai terminal tại cùng thư mục lab. Trong Terminal A, chạy:

```powershell
terraform apply -var="simulate_failure=false" -var="lock_demo_token=hold-45-a" -var="lock_demo_seconds=45"
```

Khi lệnh đang chạy và provisioner đang ngủ, chuyển sang Terminal B và thử đọc state bằng một lệnh cần lock:

```powershell
terraform plan -lock-timeout=0s -var="simulate_failure=false" -var="lock_demo_token=hold-45-a" -var="lock_demo_seconds=45"
```

Terminal B dự kiến nhận thông báo không lấy được state lock vì Terminal A đang giữ khóa. Đây là lock contention bình thường: tiến trình A còn hoạt động. Không chạy `force-unlock` trong tình huống này.

Chờ Terminal A hoàn thành, sau đó chạy lại plan ở Terminal B. Khi không còn tiến trình apply, lệnh sẽ lấy được khóa và kiểm tra state.

### Phân biệt khóa đang hoạt động và khóa bị bỏ lại

Lock đang hoạt động có một tiến trình hoặc run hợp lệ sở hữu. Khóa bị bỏ lại là lock record còn tồn tại sau khi tiến trình đã kết thúc bất thường và backend chưa tự giải phóng. Hai tình huống có cùng biểu hiện ban đầu là lệnh khác không lấy được khóa, vì vậy cần kiểm tra metadata và chủ sở hữu trước khi hành động.

Để quan sát lock bị bỏ lại, có thể mở rộng bài lab trên một backend từ xa chuyên dụng có hỗ trợ lock, chẳng hạn S3 native lock file hoặc HCP Terraform. Không dùng backend production. Chạy một apply dài trong sandbox, xác nhận lock đã được tạo, rồi chỉ trong môi trường thử nghiệm mới mô phỏng runner bị dừng bất thường theo quy trình vận hành của nền tảng. Sau đó:

1. Kiểm tra danh sách run/job và xác nhận không còn tiến trình apply đang hoạt động.
2. Đọc lock metadata: lock ID, operation, người giữ khóa, thời điểm tạo, đường dẫn state và thông tin host/version nếu backend cung cấp.
3. Đối chiếu với log runner và lịch sử pipeline để chắc chắn lock thuộc lần chạy đã kết thúc.
4. Chỉ khi xác nhận lock thực sự bị bỏ lại, dùng lock ID chính xác để gỡ.

```powershell
terraform force-unlock LOCK_ID
```

Thay `LOCK_ID` bằng ID đã đọc từ thông báo hoặc metadata của backend. Lệnh có thể yêu cầu xác nhận. Không đoán ID, không xóa object/file lock trực tiếp và không dùng `-force` nếu chưa hiểu hậu quả. Sau khi gỡ khóa, chạy plan để kiểm tra state và tài nguyên trước khi apply tiếp.

Local backend có thể tự giải phóng khóa hệ điều hành khi tiến trình kết thúc, kể cả khi bị dừng. Nếu sau khi kết thúc tiến trình không còn lock, hãy ghi nhận đó là hành vi của backend và dừng phần mô phỏng stale lock tại đây. Không tạo lock giả hoặc xóa lock file để ép ra lỗi. Mục tiêu là học cách xác minh trạng thái thực tế, không phải buộc mọi backend biểu hiện giống nhau.

### Khi nào không được force-unlock?

- Khi tiến trình giữ khóa vẫn đang chạy hoặc trạng thái run chưa rõ.
- Khi có pipeline khác đang apply cùng state.
- Khi chưa xác minh backend, workspace, state path hoặc lock ID.
- Khi chỉ thấy thông báo lock mà chưa kiểm tra owner và thời điểm.
- Khi định dùng force-unlock để bỏ qua lỗi quyền, mạng hoặc backend.

Nếu không chắc chắn, chờ người vận hành sở hữu run xác nhận hoặc chuyển sự cố theo quy trình của nhóm. `-lock=false` làm mất bảo vệ đồng thời và có thể khiến state bị ghi đè; không dùng nó như cách sửa lỗi lock.

## Phần 3: sao lưu state sau khi hệ thống ổn định

Sau khi apply thành công với `simulate_failure=false`, liệt kê resource và tạo bản sao state. Với local backend, file state nằm tại `state/terraform.tfstate`:

```powershell
terraform state list
Copy-Item -LiteralPath state/terraform.tfstate -Destination state-backups/checkpoint.tfstate
Get-Item state-backups/checkpoint.tfstate
```

Lưu lại thời điểm, commit/cấu hình, workspace và phiên bản Terraform đi kèm bản backup. Không sửa nội dung backup bằng tay. Bảo vệ file vì state có thể chứa dữ liệu nhạy cảm.

Với remote backend, không giả định có một file state cục bộ để copy. Dùng cơ chế versioning/snapshot của backend hoặc xuất state bằng:

```bash
terraform state pull > state-backups/checkpoint.tfstate
```

Lưu file ở vị trí được mã hóa và phân quyền. Không commit file state vào Git. Với PowerShell, cần ghi output thành UTF-8 không BOM theo quy trình của tổ chức; không dùng một lệnh ghi file mặc định nếu nó chuyển JSON sang UTF-16.

## Phần 4: mô phỏng mất state và khôi phục từ bản sao lưu

Phần này chỉ thực hiện trên local backend trong thư mục lab. Trước khi thao tác, xác nhận không có Terraform process nào đang chạy và không có terminal nào giữ lock.

Kiểm tra file state hiện tại và bản backup:

```powershell
Get-Item state/terraform.tfstate
Get-Item state-backups/checkpoint.tfstate
```

Giả lập state file bị mất bằng cách chuyển nó vào thư mục cách ly, không xóa:

```powershell
Move-Item -LiteralPath state/terraform.tfstate -Destination quarantine/terraform.tfstate.before-restore
```

Khôi phục snapshot đã lưu:

```powershell
Copy-Item -LiteralPath state-backups/checkpoint.tfstate -Destination state/terraform.tfstate
```

Đọc lại state và lập plan:

```powershell
terraform state list
terraform plan -var="simulate_failure=false" -var="lock_demo_token=hold-45-a" -var="lock_demo_seconds=45"
```

Trong bài lab, plan dự kiến không có thay đổi vì bản backup được tạo sau lần apply thành công và resource `terraform_data` không đại diện cho tài nguyên từ xa. Nếu plan đề xuất tạo lại hoặc xóa resource, dừng lại và so sánh backup với state trước khi khôi phục. Không apply một plan chưa hiểu rõ.

Giữ file `quarantine/terraform.tfstate.before-restore` cho đến khi hoàn tất xác minh. Sau khi bài lab kết thúc, có thể dọn thư mục lab theo chính sách máy làm việc; không áp dụng quy trình dọn dẹp này cho state hoặc backup thật.

### Phục hồi state từ xa cần thêm bước kiểm soát

Khi state thuộc remote backend, quy trình phục hồi cần:

1. Dừng pipeline và xác nhận không còn apply đang chạy.
2. Xác minh backend, workspace, state key, lineage và serial.
3. Lưu bản state hiện tại để đối chiếu trước khi thay đổi.
4. Chọn đúng version backup từ lịch sử backend và xác minh thời điểm của nó.
5. So sánh các resource address/ID trong bản backup với tài nguyên thực tế.
6. Dùng quy trình khôi phục được backend và tổ chức hỗ trợ; không tự ghi đè state đang được cập nhật.
7. Chạy plan và review toàn bộ hành động sau phục hồi.

Nếu dùng `terraform state push`, Terraform kiểm tra lineage và serial để tránh ghi đè state mới hơn. Không dùng `-force` để vượt qua các kiểm tra này chỉ nhằm làm lệnh thành công. Một bản backup cũ có thể thiếu resource được tạo sau thời điểm backup; phục hồi nó mà không đối chiếu có thể làm Terraform mất binding và đề xuất tạo trùng tài nguyên.

## Phần 5: đọc kết quả và hoàn thành runbook

Điền kết quả quan sát vào bảng sau trong ghi chú thực hành của bạn:

| Điểm kiểm tra | Bằng chứng cần ghi nhận |
|---|---|
| Apply lỗi một phần | Resource address đã tạo, resource bị taint, resource bị chặn bởi dependency và dòng lỗi chính |
| Apply phục hồi | Thay đổi biến đã sửa, hành động trong recovery plan và trạng thái sau apply |
| Lock contention | Lệnh ở Terminal B, lock ID/metadata được hiển thị và tiến trình đang giữ khóa |
| Stale lock (nếu backend tái hiện được) | Bằng chứng tiến trình đã kết thúc, lock metadata, lý do xác định stale và thao tác gỡ khóa |
| State backup | Thời điểm tạo, vị trí, kích thước file và quyền truy cập |
| State restore | Resource address trước/sau, kết quả plan và các khác biệt cần giải thích |

Trả lời các câu hỏi:

1. Vì sao resource đã tạo trước khi lỗi vẫn có thể tồn tại sau một lần apply thất bại?
2. Vì sao `terraform state list` không đủ để chứng minh tài nguyên từ xa còn tồn tại và đang hoạt động?
3. Dấu hiệu nào chứng minh một lock đang hoạt động? Bằng chứng nào cần có trước khi kết luận lock bị bỏ lại?
4. Vì sao không được dùng `force-unlock` khi một apply khác vẫn chạy?
5. Bản state backup phục hồi được thông tin gì? Nó không phục hồi được dữ liệu nào?
6. Nếu bản backup có serial cũ hơn state hiện tại, cần kiểm tra điều gì trước khi phục hồi?
7. Nếu plan sau restore đề xuất tạo lại resource production, bạn cần làm gì trước khi apply?

## Mở rộng: áp dụng vào backend từ xa

Sau khi hoàn thành lab local, có thể lặp lại phần lock và backup trong một tài khoản sandbox riêng. Ví dụ backend S3 hỗ trợ native lock file:

```hcl
terraform {
  backend "s3" {
    bucket       = "REPLACE_WITH_SANDBOX_STATE_BUCKET"
    key          = "recovery-lab/terraform.tfstate"
    region       = "REPLACE_WITH_APPROVED_REGION"
    use_lockfile = true
  }
}
```

Bucket, key và region phải là giá trị của sandbox đã được phê duyệt. Dùng danh tính ngắn hạn với quyền tối thiểu cần thiết cho state object và lock file. Bật versioning, mã hóa và audit theo chính sách của tổ chức. Không dùng bucket chứa state production để thử nghiệm.

Chạy một apply dài ở terminal A và thử một plan khác ở terminal B để quan sát lock contention. Nếu muốn mô phỏng tiến trình bị dừng bất thường, chỉ thực hiện trên sandbox, sau khi đã hiểu cách backend xử lý lock và có thể kiểm tra run đang hoạt động. Sau khi xác minh lock bị bỏ lại, dùng `terraform force-unlock` với đúng ID. Không xóa trực tiếp `.tflock` trong bucket.

Khi chuyển từ local backend sang backend từ xa, Terraform có thể yêu cầu migrate state. Đọc kỹ thông báo, xác nhận đích là key sandbox và backup state local trước khi chấp nhận migration. Không đổi backend trong một thư mục đang chứa state thật chỉ để thực hiện phần mở rộng.

## Tiêu chí hoàn thành

- [ ] Đã khởi tạo lab với local backend và không dùng credential cloud.
- [ ] Đã tạo được một lần apply thất bại có chủ đích và đọc state sau lỗi.
- [ ] Đã xác định resource bị taint và resource chưa được tạo do dependency.
- [ ] Đã sửa input, tạo recovery plan mới và apply thành công.
- [ ] Đã quan sát lock contention bằng hai terminal và không gỡ khóa đang hoạt động.
- [ ] Đã phân biệt rõ stale lock với lock đang được tiến trình hợp lệ giữ; nếu local backend tự giải phóng thì đã ghi nhận kết quả đó.
- [ ] Đã tạo bản backup state sau khi hệ thống lab ổn định.
- [ ] Đã mô phỏng mất state bằng cách cách ly file và khôi phục từ backup.
- [ ] Đã chạy plan sau restore và giải thích mọi hành động được đề xuất.
- [ ] Đã ghi lại bằng chứng, điểm cần cải thiện và giới hạn của bài mô phỏng.

## Kết luận

Một lần apply thất bại có thể để lại các resource đã tạo thành công và state ở trạng thái trung gian. Người vận hành cần đọc log, kiểm tra state và hiểu dependency graph trước khi chạy lại. State lock bảo vệ các lần ghi đồng thời; chỉ gỡ khóa khi đã xác minh tiến trình giữ khóa kết thúc và backend thực sự còn lock bị bỏ lại. Bản sao lưu state giúp khôi phục quan hệ quản lý của Terraform, còn dữ liệu ứng dụng cần backup và quy trình restore riêng.

Bài lab này tạo một quy trình có thể lặp lại: cố ý gây lỗi trong môi trường cô lập, sửa nguyên nhân, quan sát lock, sao lưu state, phục hồi bản sao và kiểm tra plan. Khi chuyển các bước đó sang môi trường thật, phải bổ sung kiểm tra tài nguyên từ xa, bảo vệ bí mật, phê duyệt thay đổi và quy trình backup/restore của từng dịch vụ.
