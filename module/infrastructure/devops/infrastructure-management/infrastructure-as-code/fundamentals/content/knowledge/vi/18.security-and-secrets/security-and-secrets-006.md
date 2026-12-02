# Giới hạn của việc che giá trị nhạy cảm trên giao diện

Trong Infrastructure as Code (IaC), cấu hình thường cần những dữ liệu như mật khẩu database, token API, private key hoặc thông tin xác thực của dịch vụ. Công cụ IaC có thể che các giá trị này trong một số màn hình hoặc dòng thông báo để tránh người xem vô tình nhìn thấy chúng. Tuy nhiên, việc che trên giao diện chỉ là một lớp bảo vệ cách hiển thị. Nó không tự mã hóa dữ liệu, không ngăn người có quyền đọc state lấy giá trị và không bảo đảm bí mật không xuất hiện trong log, tệp kế hoạch hoặc artifact.

Với Terraform, thuộc tính `sensitive = true` đánh dấu một giá trị là nhạy cảm để Terraform hạn chế hiển thị giá trị đó trong một số đầu ra CLI. State, saved plan và các giao diện xuất dữ liệu có cấu trúc vẫn có thể chứa giá trị gốc. Vì vậy, bí mật cần được bảo vệ trong toàn bộ vòng đời: lúc cấp vào, khi công cụ xử lý, khi lưu state hoặc plan, khi ghi log, khi truyền giữa các job và khi hết hạn.

## 1. `sensitive` thực sự làm gì?

Terraform cho phép đánh dấu biến đầu vào là nhạy cảm:

```hcl
variable "database_password" {
  description = "Mật khẩu quản trị database"
  type        = string
  sensitive   = true
  nullable    = false
}
```

Khi biến được sử dụng trong cấu hình, Terraform có thể che giá trị trong các thông báo plan/apply thông thường. Thay vì in mật khẩu, giao diện thường hiển thị một dấu hiệu như `(sensitive value)`.

Thuộc tính `sensitive` là metadata về cách hiển thị và xử lý giá trị trong Terraform. Nó không phải cơ chế mã hóa. Nó cũng không tự tạo secret store, không kiểm soát ai được đọc state và không ngăn provider gửi giá trị đến API cần thiết để thực hiện thao tác.

Ví dụ, một resource có thể nhận mật khẩu từ biến:

```hcl
resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = "db.t3.small"
  username          = "app_admin"
  password          = var.database_password
  skip_final_snapshot = false
}
```

Đây là đoạn minh họa việc truyền biến nhạy cảm vào thuộc tính resource; cấu hình triển khai thực tế còn cần các thuộc tính mạng, lưu trữ, mã hóa, backup và các yêu cầu của provider. Terraform có thể che mật khẩu trên plan output, nhưng provider vẫn cần nhận giá trị để gửi yêu cầu đến dịch vụ.

## 2. Che trên CLI không có nghĩa giá trị đã biến mất

Trong đầu ra CLI thông thường, Terraform cố gắng ẩn các giá trị được đánh dấu nhạy cảm. Điều này giảm nguy cơ người xem terminal hoặc log đơn giản nhìn thấy bí mật. Tuy nhiên, một số cách xuất dữ liệu có thể hiển thị giá trị gốc.

Cần đặc biệt cẩn trọng với:

- `terraform output -raw <name>`: in trực tiếp giá trị output, kể cả khi output được đánh dấu nhạy cảm.
- `terraform output -json`: xuất output theo JSON và có thể hiển thị giá trị nhạy cảm ở dạng rõ.
- `terraform show -json <plan-file>`: biểu diễn plan ở dạng JSON; dữ liệu nhạy cảm có thể hiện diện trong cấu trúc giá trị, cùng metadata đánh dấu nhạy cảm.
- `terraform state pull`: xuất nội dung state ra đầu ra; state có thể chứa bí mật.

Các lệnh này có ích cho tích hợp và điều tra, nhưng chỉ nên chạy trong môi trường được phép, nơi stdout không bị thu thập vào log công khai hoặc lưu ở nơi nhiều người truy cập. Không nên đưa chúng vào pipeline chỉ để tiện debug mà chưa đánh giá dữ liệu được in ra.

Việc đánh dấu output cũng cần được thực hiện rõ ràng nếu output có thể chứa bí mật:

```hcl
output "database_password" {
  value     = var.database_password
  sensitive = true
}
```

Ví dụ này cho thấy cách khai báo output nhạy cảm; thiết kế tốt thường tránh công bố password qua output nếu thành phần tiêu thụ có thể lấy secret trực tiếp từ secret manager. Đánh dấu output không loại bỏ giá trị khỏi state.

## 3. State có thể lưu giá trị nhạy cảm

Terraform state ánh xạ resource trong cấu hình với tài nguyên thực tế và lưu các thuộc tính mà provider cần để quản lý vòng đời. Tùy resource và provider, state có thể chứa:

- Mật khẩu hoặc token được truyền vào resource.
- Giá trị do API trả về hoặc thuộc tính kết nối.
- Output của root module, kể cả output được đánh dấu `sensitive`.
- Thông tin định danh, mạng và cấu hình nội bộ có thể hữu ích cho kẻ tấn công.

Do đó, việc terminal hiển thị `(sensitive value)` không có nghĩa state chỉ lưu dấu che. Người có quyền đọc state có thể tiếp cận dữ liệu gốc. Tương tự, một bản backup state cũ vẫn có thể chứa secret đã được xoay vòng hoặc thu hồi.

Các biện pháp cần có:

1. Dùng remote backend phù hợp cho nhóm, với mã hóa khi truyền và khi lưu.
2. Giới hạn quyền đọc/ghi state theo môi trường và vai trò.
3. Bảo vệ cả state version, backup và bản sao được tải xuống.
4. Không commit `terraform.tfstate`, `terraform.tfstate.backup` hoặc bản state vào Git.
5. Bật audit log và theo dõi các thao tác đọc, tải, ghi và xóa state.
6. Xem xét state như dữ liệu nhạy cảm ngay cả khi cấu hình không chứa mật khẩu rõ ràng.

Mã hóa backend bảo vệ dữ liệu lưu trữ, nhưng người hoặc workload có quyền đọc state vẫn có thể lấy nội dung sau khi backend giải mã. Mã hóa và phân quyền phải được dùng cùng nhau.

## 4. Saved plan cũng có thể chứa bí mật

Khi tạo plan lưu ra tệp, Terraform ghi lại thông tin cần thiết để áp dụng kế hoạch đó. Tệp plan có thể chứa các giá trị nhạy cảm hoặc dữ liệu chi tiết về hạ tầng, kể cả khi phần hiển thị trên terminal đã che các giá trị đó.

```bash
terraform plan -out=change.tfplan
```

Không nên coi `change.tfplan` là một báo cáo vô hại. Hãy bảo vệ nó tương tự state:

- Lưu trong artifact store riêng tư, có mã hóa và giới hạn quyền tải.
- Gắn artifact với commit, run ID, môi trường và lần review cụ thể.
- Không đính kèm plan nhị phân vào pull request công khai hoặc chat.
- Đặt thời hạn lưu phù hợp và xóa khi không còn mục đích sử dụng.
- Không chuyển plan qua nơi có thể ghi lại nội dung hoặc cho người không được phép truy cập.

Nếu pipeline tách job plan và apply, job apply cần tải đúng artifact đã được review và xác minh nguồn gốc. Không tạo lại plan âm thầm rồi dùng thay artifact đã phê duyệt. Khi plan không còn hợp lệ, cần tạo plan mới và review lại.

## 5. Log debug và thông báo lỗi có thể làm lộ bí mật

Giá trị nhạy cảm có thể xuất hiện ngoài plan/state. Các nguồn rò rỉ thường gặp gồm:

| Nguồn | Vì sao có rủi ro? | Cách kiểm soát |
|---|---|---|
| Terraform debug log (`TF_LOG`) | Log chi tiết có thể ghi request, response hoặc giá trị xử lý | Chỉ bật khi cần, giới hạn quyền và thời hạn lưu, lọc trước khi chia sẻ |
| Provider log | Provider có thể ghi thuộc tính hoặc payload API | Kiểm tra hành vi logging, tránh bật debug dài hạn trên production |
| Crash log và báo cáo lỗi | Có thể chứa dữ liệu ngữ cảnh hoặc cấu trúc nhạy cảm | Lưu riêng tư, kiểm tra trước khi gửi hỗ trợ |
| Shell history | Giá trị truyền trực tiếp trong lệnh có thể được lưu lại | Không đặt secret literal trong command line |
| Process arguments | Tham số có thể quan sát được bởi tiến trình hoặc người dùng khác trên máy | Dùng secret injection an toàn thay cho tham số dòng lệnh |
| CI/CD console output | Script có thể echo biến hoặc in lỗi chứa secret | Không bật trace không cần thiết, dùng cơ chế mask và rà soát log |
| Artifact và cache | Tệp tạm có thể giữ state, plan hoặc rendered config | Phân loại, hạn chế truy cập và dọn theo vòng đời |

Che giá trị ở một dòng log không bảo đảm mọi dạng biểu diễn đều được che. Nếu secret được nối thêm tiền tố/hậu tố, mã hóa, chia nhỏ, chuyển sang Base64 hoặc xuất hiện trong thông báo lỗi theo định dạng khác, bộ lọc log có thể không nhận diện được.

Không nên dùng `TF_LOG=TRACE` hoặc debug logging chi tiết như thiết lập thường trực. Khi cần bật để điều tra, hãy giới hạn thời gian, phạm vi người truy cập và nơi lưu; sau đó kiểm tra log trước khi gửi ra ngoài.

## 6. Che trên giao diện CI/CD có giới hạn

Nhiều hệ thống CI/CD hỗ trợ secret masking: khi một giá trị đã đăng ký xuất hiện trong log, hệ thống cố gắng thay nó bằng dấu `***`. Đây là biện pháp hữu ích nhưng không phải bảo đảm tuyệt đối.

Các giới hạn thường gặp:

- Bộ lọc chỉ nhận diện giá trị chính xác đã đăng ký; biến thể đã encode hoặc ghép chuỗi có thể không được che.
- Secret nhiều dòng, dữ liệu nhị phân hoặc giá trị được cắt thành từng phần có thể vượt khỏi quy tắc masking.
- Script có thể ghi secret ra file, artifact, cache hoặc thông báo lỗi thay vì console.
- Một job có quyền đọc secret vẫn có thể cố tình gửi giá trị ra ngoài.
- Người có quyền truy cập runner hoặc hệ thống log có thể có thêm cách đọc môi trường và tệp tạm.
- Masking không ngăn secret bị lộ trong request tới API, state hoặc plan.

Vì vậy, masking chỉ là lớp giảm rủi ro hiển thị. Cần kết hợp phân quyền job, runner isolation, secret manager, log policy, artifact control và audit.

## 7. Bí mật có thể rò rỉ qua output và biểu thức

Một module có thể vô tình làm lộ secret khi đưa nó vào output, local, thông báo hoặc cấu trúc được xuất ra. Một số biểu thức Terraform giữ metadata nhạy cảm lan truyền từ input; tuy nhiên, không nên dựa hoàn toàn vào việc suy luận này để bảo vệ mọi giá trị.

Hãy kiểm tra kỹ các trường hợp:

- Output trực tiếp hoặc gián tiếp chứa password/token.
- Dùng `nonsensitive()` để bỏ đánh dấu nhạy cảm.
- Ghép secret vào tên resource, tag, URL hoặc thông báo lỗi.
- Truyền secret qua module trung gian hoặc biến môi trường không cần thiết.
- In object lớn chứa cả trường bình thường và trường nhạy cảm.

Hàm `nonsensitive()` chủ động gỡ nhãn nhạy cảm khỏi một giá trị. Chỉ dùng khi đã chứng minh giá trị đó không còn chứa dữ liệu bí mật. Nếu dùng để làm cho output hoặc plan “dễ đọc hơn” mà không đánh giá nội dung, có thể khiến Terraform hiển thị dữ liệu đáng lẽ phải được che.

Thiết kế ưu tiên là truyền định danh hoặc tên tham chiếu của secret, thay vì truyền giá trị secret qua nhiều module. Thành phần cần bí mật nên đọc nó từ secret manager với quyền riêng và trong thời gian cần thiết.

## 8. Cấp bí mật an toàn cho Terraform

Không nên ghi secret trực tiếp trong `.tf`, `.tfvars` được commit hoặc câu lệnh shell. Các nguồn cấp thường dùng gồm:

- Secret manager của cloud hoặc tổ chức.
- Kho bí mật tích hợp với CI/CD.
- Workload identity hoặc role ngắn hạn để truy cập dịch vụ.
- Biến môi trường được runner cấp từ secret store khi chạy job, nếu phù hợp với mô hình bảo vệ của runner.

Ví dụ Terraform nhận một biến từ môi trường thông qua tiền tố `TF_VAR_`:

```powershell
$env:TF_VAR_database_password = <secret được CI cấp>
terraform plan
```

Đây chỉ là cách truyền biến, không phải cơ chế bảo vệ hoàn chỉnh. Biến môi trường có thể được tiến trình khác cùng quyền trên runner quan sát; không nên dùng runner dùng chung không đáng tin cậy hoặc in toàn bộ environment trong log. Cách cấp secret cần tuân theo khả năng của nền tảng CI/CD và secret manager.

Ưu tiên workload identity hoặc credential ngắn hạn để runner lấy secret theo quyền và thời gian giới hạn. Không dùng một access key dài hạn có quyền quản trị cho mọi job và mọi môi trường.

## 9. Giá trị ephemeral và giới hạn của nó

Một số phiên bản Terraform hỗ trợ ephemeral input variables và ephemeral resources trong những ngữ cảnh được phép. Giá trị ephemeral được thiết kế để không được ghi vào plan hoặc state theo cách thông thường, phù hợp với một số dữ liệu chỉ cần tồn tại trong lúc thực thi.

Tuy nhiên, ephemeral không phải giải pháp áp dụng được cho mọi biến hoặc mọi thuộc tính. Terraform chỉ cho phép dùng chúng trong các ngữ cảnh hỗ trợ; phiên bản Terraform và provider/resource phải đáp ứng yêu cầu tương ứng. Giá trị vẫn có thể đi qua bộ nhớ tiến trình, provider, API, log hoặc hệ thống secret injection trong lúc chạy.

Trước khi dùng, cần kiểm tra tài liệu phiên bản Terraform và provider, xác nhận vị trí sử dụng được hỗ trợ và đánh giá liệu giá trị có thể bị ghi ở nơi khác hay không. Không nên thay `sensitive = true` bằng `ephemeral = true` một cách máy móc.

## 10. Ranh giới bảo vệ trong toàn bộ vòng đời bí mật

Một secret có thể đi qua nhiều lớp từ lúc tạo đến lúc thu hồi:

```mermaid
flowchart TD
    A[Secret manager] --> B[CI runner lấy secret]
    B --> C[Terraform process]
    C --> D[Provider]
    D --> E[API dịch vụ đích]
    C --> F[State / plan nếu có lưu]
    C --> G[Log / output / artifact]
    F --> H[Backend được mã hóa và phân quyền]
    G --> I[Kho log và artifact có kiểm soát]
```

Ở mỗi bước cần hỏi:

1. Ai có thể đọc giá trị?
2. Giá trị có được ghi xuống đĩa hoặc artifact không?
3. Log có thể chứa giá trị hoặc dạng biểu diễn khác không?
4. Dữ liệu được mã hóa và phân quyền ở đâu?
5. Khi job kết thúc, giá trị còn tồn tại ở đâu?
6. Khi secret bị xoay vòng hoặc thu hồi, bản sao cũ được xử lý thế nào?

Không thể bảo vệ bí mật chỉ bằng cách che ở đầu ra cuối cùng. Cần giảm số nơi secret xuất hiện, giảm thời gian tồn tại, giới hạn danh tính được đọc và bảo vệ mọi bản sao.

## 11. Checklist cho pipeline IaC

Trước khi chạy plan/apply trong CI/CD, nhóm nên xác nhận:

- Secret được lấy từ secret manager hoặc cơ chế cấp credential được phê duyệt.
- Job chỉ nhận secret cần thiết cho môi trường đang triển khai.
- Credential có thời hạn ngắn và quyền tối thiểu.
- Không có secret literal trong mã nguồn, tệp biến được commit hoặc command line.
- Không echo secret, dump environment hoặc bật shell tracing không cần thiết.
- `sensitive` được khai báo cho input/output nhạy cảm, nhưng không xem đó là mã hóa.
- State backend được mã hóa và giới hạn quyền đọc/ghi.
- Saved plan và artifact được lưu riêng tư, có retention và kiểm soát tải xuống.
- Log debug chỉ bật khi cần và được rà soát trước khi chia sẻ.
- Các lệnh `terraform output -json`, `-raw`, `terraform show -json` và `terraform state pull` chỉ chạy trong ngữ cảnh được bảo vệ.
- Runner không dùng chung với job không tin cậy và workspace được dọn sau khi chạy.
- Có quy trình xoay vòng hoặc thu hồi secret khi nghi ngờ lộ lọt.

## 12. Khi phát hiện bí mật bị lộ

Nếu secret xuất hiện trong log, plan, state, artifact, repository hoặc ticket, hãy coi đó là sự cố bí mật. Xóa dòng hiển thị không làm giá trị cũ mất hiệu lực và không xóa mọi bản sao.

Quy trình xử lý thường gồm:

1. Xác định loại secret, hệ thống phát hành và phạm vi quyền của nó.
2. Thu hồi hoặc xoay vòng secret; ưu tiên vô hiệu hóa credential có nguy cơ bị sử dụng.
3. Kiểm tra audit log để xác định truy cập bất thường và tài nguyên có thể bị ảnh hưởng.
4. Hạn chế quyền truy cập artifact, log hoặc state đang chứa giá trị.
5. Xác định mọi nơi có bản sao: CI log, cache, plan, state version, backup, repository history và thông báo.
6. Làm sạch hoặc hết hạn bản sao theo quy trình của tổ chức, đồng thời giữ bằng chứng cần thiết cho điều tra.
7. Cấp secret mới qua secret manager và xác minh pipeline hoạt động với credential mới.
8. Bổ sung kiểm tra để ngăn cùng loại rò rỉ tái diễn.

Không trì hoãn xoay vòng credential chỉ để chờ xóa sạch mọi bản sao. Nếu bí mật đã được ghi vào lịch sử Git hoặc artifact, nó có thể đã được sao chép; thu hồi giá trị cũ là bước quan trọng.

## 13. Tình huống thực tế

Một pipeline Terraform triển khai database production. Biến `database_password` được đánh dấu `sensitive = true`, nên terminal chỉ hiển thị dấu che khi plan. Tuy nhiên, job tạo `change.tfplan`, lưu artifact vào hệ thống CI và một bước debug chạy `terraform show -json` rồi ghi toàn bộ kết quả ra log.

Người xem log có thể tiếp cận dữ liệu nhạy cảm dù plan output thông thường đã che mật khẩu. Đồng thời, state backend cũng có thể lưu thuộc tính mật khẩu tùy resource/provider. Việc bật secret masking ở CI không chắc che được toàn bộ JSON hoặc các dạng biến đổi của giá trị.

Cách khắc phục gồm: dừng xuất JSON đầy đủ ra log, giới hạn quyền artifact, kiểm tra log đã phát hành, đánh giá và xoay vòng mật khẩu nếu có khả năng bị lộ, bảo vệ state backend, và thay bước debug bằng bản tóm tắt đã lọc. Pipeline vẫn có thể giữ run ID, commit, trạng thái plan và các thuộc tính không nhạy cảm để phục vụ review.

Tình huống này cho thấy việc che trên một giao diện không tự bảo vệ dữ liệu ở các kênh khác. Cần đánh giá toàn bộ đường đi của secret, không chỉ màn hình terminal.

## 14. Những điểm cần ghi nhớ

- `sensitive = true` chủ yếu kiểm soát hiển thị; nó không mã hóa hoặc tự kiểm soát quyền truy cập.
- State và saved plan có thể chứa giá trị nhạy cảm ở dạng gốc.
- `terraform output -raw`, `terraform output -json`, `terraform show -json` và `terraform state pull` có thể làm lộ dữ liệu nếu đầu ra không được bảo vệ.
- Debug log, provider log, crash report, shell history, process arguments và CI artifact đều có thể là kênh rò rỉ.
- Secret masking trong CI/CD không nhận diện mọi cách biểu diễn hoặc mọi vị trí lưu dữ liệu.
- Hạn chế output bí mật; ưu tiên truyền tham chiếu secret và để thành phần tiêu thụ đọc trực tiếp từ secret manager.
- `nonsensitive()` gỡ nhãn nhạy cảm và chỉ nên dùng sau khi xác nhận dữ liệu không còn bí mật.
- Ephemeral values chỉ dùng được trong ngữ cảnh và phiên bản hỗ trợ; chúng không bảo vệ log hoặc mọi đường truyền runtime.
- Mã hóa backend, phân quyền, audit, retention và xoay vòng credential cần phối hợp.
- Khi secret bị lộ, thu hồi hoặc xoay vòng trước, sau đó xử lý các bản sao và cải thiện quy trình.

Che giá trị nhạy cảm trên giao diện giúp giảm việc vô tình tiết lộ trong lúc đọc plan hoặc log thông thường. Nhưng bí mật vẫn có thể tồn tại trong state, plan, log, API request và artifact. Một quy trình IaC an toàn cần bảo vệ dữ liệu ở mọi nơi nó đi qua, giới hạn người và tiến trình có quyền truy cập, đồng thời có khả năng phát hiện và xử lý khi secret bị lộ.
