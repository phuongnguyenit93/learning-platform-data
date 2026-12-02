# Quản lý dữ liệu tạm thời theo khả năng hỗ trợ của Terraform và provider

## 1. Dữ liệu tạm thời trong Terraform là gì?

Trong một quy trình triển khai, Terraform đôi khi cần sử dụng giá trị nhạy cảm trong thời gian ngắn: token để truy cập API, mật khẩu khởi tạo database, credential động từ secret manager hoặc thông tin kết nối được cấp theo phiên. Những giá trị này cần được sử dụng trong lúc plan/apply nhưng không nên tồn tại lâu trong state hoặc saved plan nếu không cần thiết.

Terraform có các cơ chế để hạn chế việc lưu giá trị tạm thời, gồm ephemeral values, ephemeral resources và write-only arguments. Các cơ chế này có yêu cầu phiên bản Terraform và hỗ trợ tương ứng từ provider. Không thể chỉ thêm `sensitive = true` hoặc đổi tên biến thành `temporary_password` rồi mặc định dữ liệu sẽ không được lưu.

Khi thiết kế, cần trả lời ba câu hỏi:

- Giá trị cần được che khỏi đầu ra hay cần tránh lưu trong state/plan?
- Terraform CLI phiên bản nào hỗ trợ cơ chế cần dùng?
- Provider/resource cụ thể có hỗ trợ ephemeral resource hoặc write-only argument không?

## 2. Phân biệt sensitive và ephemeral

Hai thuộc tính này giải quyết hai vấn đề khác nhau:

| Cơ chế | Mục đích | Có lưu giá trị vào state/plan không? |
| --- | --- | --- |
| `sensitive = true` | Che giá trị trong một số đầu ra CLI và giao diện Terraform | Có thể vẫn được lưu |
| `ephemeral = true` trên input variable/output phù hợp | Đánh dấu giá trị không được ghi vào state hoặc saved plan | Không lưu giá trị ephemeral trong state/plan |
| Ephemeral resource | Lấy hoặc tạo dữ liệu có vòng đời tạm thời qua provider | Giá trị kết quả không được lưu như resource state thông thường |
| Write-only resource argument | Gửi giá trị vào provider/resource mà không đọc lại hoặc lưu giá trị đó trong state/plan | Provider/Terraform không lưu giá trị argument đó |

`Sensitive` chủ yếu là kiểm soát hiển thị. `Ephemeral` kiểm soát việc lưu trữ trong state và plan ở những ngữ cảnh được Terraform cho phép. Một giá trị có thể cần cả hai: tránh hiển thị và tránh persistence.

Ví dụ, một biến mật khẩu có `sensitive = true` vẫn có thể được ghi vào state nếu truyền vào một thuộc tính resource thông thường. Đánh dấu thêm `ephemeral = true` không làm cho mọi cách sử dụng trở nên hợp lệ; giá trị ephemeral chỉ được dùng trong các ngữ cảnh ephemeral được Terraform hỗ trợ.

## 3. Các mốc phiên bản cần biết

Các tính năng quản lý giá trị tạm thời được bổ sung theo từng phiên bản Terraform:

| Tính năng | Phiên bản Terraform tối thiểu | Điều kiện bổ sung |
| --- | --- | --- |
| Ephemeral input variables, ephemeral outputs và ephemeral resources | Terraform 1.10.0 | Cấu hình phải dùng giá trị trong ngữ cảnh ephemeral hợp lệ; provider cần có ephemeral resource nếu dùng loại này |
| Write-only resource arguments | Terraform 1.11.0 | Provider/resource phải khai báo argument write-only và tài liệu hóa cách cập nhật |

Đây là yêu cầu tối thiểu của Terraform CLI, không phải cam kết rằng mọi provider hoặc resource đều hỗ trợ tính năng. Provider có thể bổ sung hỗ trợ ở phiên bản riêng, vì vậy cần kiểm tra schema và tài liệu của đúng provider version mà root module đang khóa.

Nếu module dùng `ephemeral` hoặc write-only argument, `required_version` và provider version constraint phải phản ánh đúng phiên bản tối thiểu. CI cần chạy bằng toolchain tương thích, không chỉ máy phát triển của tác giả.

## 4. Ephemeral input variable

Từ Terraform 1.10.0, input variable có thể được khai báo `ephemeral = true` để Terraform không ghi giá trị của biến vào state hoặc saved plan:

```hcl
terraform {
  required_version = ">= 1.10.0, < 2.0.0"
}

variable "vault_token" {
  description = "Token ngắn hạn dùng để xác thực với Vault"
  type        = string
  sensitive   = true
  ephemeral   = true
}

variable "vault_address" {
  description = "Địa chỉ Vault của môi trường hiện tại"
  type        = string
}
```

Giá trị token cần được cấp từ secret manager hoặc workload identity của runner. Không đặt giá trị mặc định chứa token và không commit file tfvars có secret.

Ephemeral input variable phù hợp khi Terraform chỉ cần dùng giá trị trong một ngữ cảnh không lưu trữ, chẳng hạn cấu hình provider hoặc truyền vào ephemeral resource. Nếu dùng nó trong thuộc tính resource thông thường có lưu state, Terraform sẽ từ chối vì giá trị ephemeral không được phép đi vào vị trí lưu trữ lâu dài.

## 5. Dùng ephemeral variable trong provider configuration

Một ngữ cảnh được hỗ trợ cho ephemeral value là provider configuration. Ví dụ tổng quát:

```hcl
variable "service_token" {
  type        = string
  sensitive   = true
  ephemeral   = true
  description = "Credential ngắn hạn do CI cấp"
}

provider "example" {
  endpoint = var.service_endpoint
  token    = var.service_token
}
```

`example` là provider minh họa; thuộc tính `endpoint` và `token` phải được thay bằng schema thật của provider đang dùng. Provider cần tiếp nhận credential theo cách không ghi giá trị vào state hoặc log riêng.

Việc dùng ephemeral variable không tự tạo credential ngắn hạn. Hệ thống CI hoặc workload identity phải cấp token có thời hạn, scope tối thiểu và cơ chế thu hồi phù hợp. Terraform chỉ nhận giá trị để cấu hình provider trong lần chạy.

## 6. Ephemeral resources

Ephemeral resource là một loại block riêng, được khai báo bằng từ khóa `ephemeral` thay vì `resource` hoặc `data`. Nó cho phép provider lấy hoặc tạo một giá trị tạm thời để dùng trong lần chạy Terraform mà không lưu kết quả như resource state thông thường.

Ví dụ minh họa với ephemeral password generator:

```hcl
ephemeral "random_password" "database" {
  length  = 32
  special = true
}
```

Provider `random` phải có phiên bản hỗ trợ ephemeral resource `random_password`; không phải mọi phiên bản provider đều có schema này. Kiểm tra Registry và lock file trước khi dùng ví dụ trong dự án.

Giá trị có thể được tham chiếu trong một ngữ cảnh chấp nhận ephemeral value, ví dụ write-only argument của resource. Không được đưa kết quả ephemeral vào output thông thường hoặc thuộc tính resource sẽ lưu lại giá trị trong state.

Ephemeral resource có thể lấy credential động từ một hệ thống bên ngoài hoặc tạo dữ liệu ngắn hạn. Cách cấp, gia hạn và thu hồi giá trị phụ thuộc vào provider. Không mặc định mọi ephemeral resource đều tự thu hồi secret ở hệ thống nguồn; đọc tài liệu provider về lease, TTL, renew và revoke.

## 7. Write-only resource arguments

Write-only argument cho phép Terraform gửi một giá trị vào resource/provider mà không lưu lại giá trị đó trong state hoặc saved plan. Tính năng này được Terraform hỗ trợ từ 1.11.0, nhưng provider phải khai báo argument tương ứng.

Ví dụ cấu trúc tổng quát:

```hcl
variable "database_password" {
  type      = string
  sensitive = true
  ephemeral = true
}

variable "database_password_revision" {
  description = "Tăng khi cần cập nhật mật khẩu write-only"
  type        = number
}

resource "example_database" "main" {
  username = var.database_username

  # Các thuộc tính này chỉ tồn tại nếu provider/resource hỗ trợ.
  password_wo         = var.database_password
  password_wo_version = var.database_password_revision
}
```

`example_database`, `password_wo` và `password_wo_version` là tên minh họa cho một schema provider có write-only password và trường version trigger. Chúng không phải thuộc tính chung được Terraform tự thêm vào mọi resource. Hãy dùng đúng tên argument, kiểu dữ liệu và semantics trong tài liệu provider thực tế.

Vì Terraform không lưu giá trị cũ của write-only argument, nó không thể so sánh hai mật khẩu để tự nhận biết giá trị đã đổi. Một số provider cung cấp trường version/revision riêng để người dùng tăng khi muốn gửi giá trị mới. Cơ chế trigger cụ thể phụ thuộc schema của resource.

## 8. Kết hợp ephemeral resource với write-only argument

Một mẫu thiết kế thường gặp là tạo hoặc lấy secret tạm thời rồi gửi thẳng vào write-only argument:

```hcl
ephemeral "random_password" "database" {
  length  = 32
  special = true
}

resource "example_database" "main" {
  username            = var.database_username
  password_wo         = ephemeral.random_password.database.result
  password_wo_version = var.password_revision
}
```

Ví dụ này chỉ hoạt động khi:

- Terraform CLI đáp ứng yêu cầu của ephemeral resource và write-only argument.
- Provider random có ephemeral resource `random_password`.
- Provider database có write-only argument tương ứng.
- Các giá trị ephemeral chỉ đi vào ngữ cảnh được hỗ trợ.
- Quy trình cập nhật revision phù hợp với cách provider xử lý mật khẩu.

Giá trị password không được ghi như một thuộc tính state thông thường. Tuy nhiên, database vẫn lưu hoặc xử lý thông tin xác thực theo cơ chế nội bộ của dịch vụ. Terraform không thể kiểm soát nơi hệ thống đích lưu secret sau khi nhận.

## 9. Ngữ cảnh được phép sử dụng ephemeral values

Terraform giới hạn nơi giá trị ephemeral có thể xuất hiện để tránh vô tình lưu chúng. Các ngữ cảnh thường được hỗ trợ gồm:

- Provider configuration.
- Input của ephemeral resource.
- Write-only resource arguments.
- Connection/provisioner context phù hợp.
- Ephemeral output của child module.
- Các biểu thức/giá trị khác vẫn giữ tính ephemeral và được dùng trong ngữ cảnh hợp lệ.

Ví dụ truyền ephemeral value vào connection context:

```hcl
variable "ssh_private_key" {
  type      = string
  sensitive = true
  ephemeral = true
}

resource "example_instance" "app" {
  # Resource arguments thông thường không nhận secret ephemeral.
  image_id = var.image_id

  connection {
    type        = "ssh"
    user        = "deploy"
    private_key = var.ssh_private_key
    host        = self.public_ip
  }
}
```

Ví dụ minh họa cú pháp connection trong trường hợp resource/provider hỗ trợ provisioner connection. Không phải resource nào cũng có provisioner hoặc connection block.

Không đưa giá trị ephemeral vào `tags`, tên resource, output root module hoặc thuộc tính thông thường chỉ để tiện sử dụng. Nếu Terraform cần lưu một giá trị để lập kế hoạch cho lần sau, giá trị đó không phù hợp làm ephemeral.

## 10. Ephemeral output trong child module

Một child module có thể xuất giá trị ephemeral cho module cha bằng output được đánh dấu `ephemeral = true`:

```hcl
output "generated_token" {
  description = "Token tạm thời để module cha sử dụng trong ngữ cảnh ephemeral"
  value       = ephemeral.example_token.session.value
  sensitive   = true
  ephemeral   = true
}
```

Đầu ra ephemeral không được ghi vào state như output thông thường. Root module không thể xuất một ephemeral value thành output bền vững để người dùng đọc sau khi apply; giá trị chỉ được truyền tiếp trong các ngữ cảnh Terraform cho phép.

Nếu một module con cần trả về ID hoặc metadata không nhạy cảm, hãy dùng output thông thường. Chỉ đánh dấu ephemeral cho dữ liệu thật sự có vòng đời tạm thời và cần tránh lưu trong state/plan.

## 11. Ephemeral values không thay thế secret manager

Ephemeral giúp tránh persistence trong state và saved plan, nhưng không phải hệ thống quản lý secret. Nó không cung cấp đầy đủ:

- Kho lưu trữ bí mật có mã hóa và phân quyền.
- Quy trình rotation, revocation và audit tập trung.
- Quản lý lease/TTL ở hệ thống cấp secret.
- Xác thực workload hoặc ràng buộc danh tính CI.
- Kiểm soát việc provider, runner hoặc ứng dụng đích ghi log.

Một kiến trúc phù hợp thường để CI/workload identity xác thực với secret manager, nhận credential ngắn hạn, đưa vào Terraform như ephemeral input hoặc để provider lấy trực tiếp. Nếu ứng dụng có thể lấy secret lúc runtime, thường nên cấp quyền workload identity cho ứng dụng thay vì để Terraform đọc rồi truyền mật khẩu.

## 12. Dữ liệu ephemeral vẫn có thể xuất hiện ở nơi khác

Không được hiểu “không lưu trong state/plan” là “không thể bị lộ”. Trong lúc chạy, giá trị có thể tồn tại trong bộ nhớ tiến trình, biến môi trường, request gửi tới provider/API hoặc hệ thống đích.

Các vị trí vẫn cần bảo vệ:

- CI environment và runner process.
- Shell history, command line và debug trace.
- Provider diagnostics, HTTP request/response và crash log.
- Secret manager audit log và cloud audit log.
- Provisioner output hoặc ứng dụng nhận credential.
- Log của dịch vụ đích và hệ thống giám sát.

Ephemeral không xóa dấu vết mà hệ thống bên ngoài đã ghi lại. Vì vậy, vẫn cần hạn chế quyền, tắt shell tracing khi xử lý secret, không in biến môi trường và dùng credential có TTL ngắn.

## 13. Saved plan và quy trình plan/apply tách biệt

Ephemeral value không được lưu trong saved plan. Khi dùng saved plan, cần bảo đảm giá trị tạm thời có sẵn tại giai đoạn thực thi cần nó, thông qua cùng secret manager hoặc workload identity đã được phê duyệt.

Ví dụ luồng:

```text
CI plan job
  -> nhận workload identity
  -> lấy ephemeral credential
  -> terraform plan -out=tfplan
  -> lưu plan trong artifact store được bảo vệ

CI apply job
  -> approval môi trường
  -> nhận workload identity mới
  -> lấy credential hợp lệ cho apply
  -> terraform apply tfplan
```

Không chuyển secret bằng cách đính kèm nó vào plan artifact. Nếu plan và apply chạy ở hai runner khác nhau, cấu hình để cả hai job nhận giá trị từ nguồn tin cậy với quyền phù hợp. Một số ephemeral resource có thể được đánh giá lại ở giai đoạn apply; kiểm tra semantics provider để biết giá trị có thể thay đổi giữa các lần chạy hay không.

Plan artifact vẫn có thể chứa nhiều dữ liệu nhạy cảm khác ngoài ephemeral value. Hãy bảo vệ saved plan như dữ liệu nhạy cảm, dù mục tiêu của ephemeral là không ghi chính giá trị đó vào plan.

## 14. Provider support là điều kiện bắt buộc

Terraform CLI có thể hiểu cú pháp ephemeral, nhưng provider quyết định resource/argument nào có hỗ trợ. Trước khi thiết kế, kiểm tra:

1. Provider source address và phiên bản đang dùng.
2. Resource có được cung cấp dưới dạng `ephemeral` block hay không.
3. Resource thông thường có write-only argument nào và tên chính xác là gì.
4. Argument có yêu cầu trường version/revision để phát hiện cập nhật không.
5. Provider có mô tả lease, TTL, renew, revoke hoặc cleanup không.
6. Giá trị có xuất hiện trong diagnostic, log hoặc response ngoài Terraform không.
7. Tính năng có hoạt động với phiên bản Terraform CLI trong `required_version` không.

Không thể chuyển một resource thường thành ephemeral chỉ bằng cách đổi từ khóa `resource` thành `ephemeral`. Provider phải đăng ký loại ephemeral resource và triển khai hành vi tương ứng.

Tương tự, không thể tự đặt hậu tố `_wo` vào một argument bất kỳ để biến nó thành write-only. Tên và semantics do provider định nghĩa.

## 15. Khi provider chưa hỗ trợ ephemeral hoặc write-only

Nếu provider/resource chưa có hỗ trợ cần thiết, không giả vờ rằng `sensitive = true` mang lại cùng mức bảo vệ. Có thể cân nhắc:

- Để ứng dụng hoặc workload tự lấy secret từ secret manager lúc runtime.
- Dùng workload identity thay cho mật khẩu dài hạn.
- Chọn provider/resource version có hỗ trợ chính thức sau khi kiểm thử nâng cấp.
- Thiết kế luồng triển khai không cần Terraform đọc giá trị bí mật.
- Hạn chế phạm vi state/backend và quyền người có thể đọc state.
- Rotate secret sau khi dùng nếu hệ thống hỗ trợ và rủi ro yêu cầu.

Nếu buộc phải dùng thuộc tính thông thường khiến giá trị được lưu trong state, hãy ghi nhận rõ rủi ro, giới hạn quyền state, mã hóa backend, bảo vệ backup/plan và đặt rotation policy. Không tuyên bố dữ liệu “ephemeral” nếu nó vẫn được lưu bền vững.

## 16. Kiểm tra state và plan sau khi thiết kế

Không chỉ dựa vào HCL để khẳng định secret không được lưu. Cần kiểm tra bằng môi trường thử nghiệm và phiên bản Terraform/provider thực tế:

- Tạo test fixture bằng credential giả, không dùng secret production.
- Chạy plan và apply trong sandbox với state riêng.
- Kiểm tra output hiển thị và saved plan theo quy trình bảo mật.
- Kiểm tra state bằng công cụ có quyền hạn chế; tránh in nội dung nhạy cảm ra log.
- Xác minh write-only argument không xuất hiện dưới dạng giá trị lưu trong state/plan.
- Kiểm tra log provider, CI và hệ thống đích để tìm đường rò rỉ khác.
- Kiểm tra hành vi khi plan/apply chạy ở hai runner riêng.
- Xác nhận secret hết hạn hoặc bị thu hồi theo TTL/lease nếu có.

Việc kiểm tra state/plan cũng có thể tạo thêm bản sao nhạy cảm. Hãy dùng secret giả và chỉ trích xuất phần cần thiết; không đẩy toàn bộ state hoặc plan JSON vào artifact công khai.

## 17. Rotation và cập nhật write-only value

Vì write-only value không được lưu để Terraform so sánh, provider có thể cần một input revision/version riêng để biết khi nào cần gửi lại secret. Ví dụ:

```hcl
variable "password_revision" {
  description = "Tăng số này khi cần gửi mật khẩu mới"
  type        = number
}

resource "example_database" "main" {
  password_wo         = var.database_password
  password_wo_version = var.password_revision
}
```

Tên argument chỉ mang tính minh họa và phụ thuộc provider. Với resource thực tế, đọc tài liệu để biết provider so sánh revision như thế nào và liệu việc tăng version có buộc cập nhật resource hay không.

Quy trình rotation nên có:

1. Secret manager cấp giá trị mới.
2. Pipeline nhận giá trị bằng identity ngắn hạn.
3. Revision/version được tăng theo cơ chế provider.
4. Plan được review để xác nhận resource update dự kiến.
5. Apply gửi giá trị mới qua write-only argument.
6. Ứng dụng được xác minh có thể dùng credential mới.
7. Credential cũ bị revoke sau khi chuyển đổi hoàn tất.

Không dựa vào việc Terraform không lưu giá trị để kết luận rotation đã thành công. Cần kiểm tra ứng dụng và hệ thống đích sau khi thay đổi.

## 18. Các lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Chỉ dùng `sensitive = true` | Secret có thể vẫn nằm trong state/plan | Dùng ephemeral/write-only khi Terraform và provider hỗ trợ |
| Dùng ephemeral variable trong thuộc tính thông thường | Terraform từ chối vì giá trị sẽ bị lưu | Chuyển sang provider config, ephemeral resource hoặc write-only argument phù hợp |
| Đổi `resource` thành `ephemeral` mà provider không hỗ trợ | Cấu hình không hợp lệ | Kiểm tra provider schema và version |
| Tự đặt tên argument `_wo` | Provider không nhận schema đó | Dùng chính xác write-only argument được tài liệu hóa |
| Nghĩ ephemeral tự rotate/revoke secret | Credential có thể còn hiệu lực ở hệ thống nguồn | Kiểm tra lease/TTL và thiết kế rotation/revoke riêng |
| Dùng ephemeral value rồi xuất thành output bền vững | Không phù hợp ngữ cảnh và có thể bị Terraform từ chối | Truyền tiếp qua ephemeral output hoặc ngữ cảnh ephemeral hợp lệ |
| Plan/apply tách runner nhưng không cấp lại secret | Apply thiếu giá trị cần thiết | Lấy lại giá trị từ secret manager/workload identity ở apply job |
| Không kiểm tra provider version | CLI hỗ trợ nhưng resource/argument chưa có | Pin và kiểm thử provider version hỗ trợ |
| Cho rằng ephemeral loại bỏ mọi log | Secret vẫn có thể xuất hiện trong runner/provider/API log | Bảo vệ toàn bộ đường đi và không in giá trị |

## 19. Checklist trước khi sử dụng dữ liệu tạm thời

- [ ] Đã phân biệt nhu cầu che hiển thị với nhu cầu không lưu state/plan.
- [ ] Terraform CLI đáp ứng phiên bản tối thiểu: 1.10 cho ephemeral, 1.11 cho write-only arguments.
- [ ] Provider version hỗ trợ đúng ephemeral resource/write-only argument cần dùng.
- [ ] `required_version` và `required_providers` phản ánh đúng yêu cầu.
- [ ] Ephemeral value chỉ được dùng trong ngữ cảnh Terraform cho phép.
- [ ] Không truyền ephemeral value vào thuộc tính resource thông thường có persistence.
- [ ] Không hardcode secret hoặc đặt secret trong tfvars được commit.
- [ ] Credential được cấp từ secret manager hoặc workload identity.
- [ ] Plan/apply runner đều nhận được giá trị cần thiết qua kênh an toàn.
- [ ] State, saved plan, backup, log và artifact vẫn được bảo vệ.
- [ ] Provider lease/TTL/revoke và write-only revision đã được hiểu rõ.
- [ ] Đã thử nghiệm với secret giả trong sandbox.
- [ ] Đã kiểm tra state, plan, provider log và CI log mà không phát tán dữ liệu nhạy cảm.
- [ ] Có quy trình rotation, revoke và xác minh ứng dụng sau cập nhật.

## 20. Kết luận

Terraform hỗ trợ quản lý dữ liệu tạm thời thông qua ephemeral input variables, ephemeral outputs, ephemeral resources từ phiên bản 1.10.0 và write-only resource arguments từ phiên bản 1.11.0. Các tính năng này giúp tránh ghi một số giá trị nhạy cảm vào state hoặc saved plan, nhưng chỉ hoạt động khi dùng đúng ngữ cảnh và provider/resource có hỗ trợ tương ứng.

`Sensitive` chỉ che hiển thị; `ephemeral` hạn chế persistence; write-only argument cho phép gửi giá trị mà không lưu lại giá trị đó trong state/plan. Hãy kiểm tra phiên bản Terraform và provider, thiết kế cách cấp credential ngắn hạn, bảo vệ runner/log/artifact và xác minh hành vi bằng test sandbox. Nếu provider chưa hỗ trợ, chọn kiến trúc runtime secret hoặc ghi nhận rõ rủi ro lưu state thay vì giả định dữ liệu đã được bảo vệ. Quản lý dữ liệu tạm thời đúng cách cần phối hợp semantics của Terraform, schema provider và vòng đời secret ở hệ thống đích.
