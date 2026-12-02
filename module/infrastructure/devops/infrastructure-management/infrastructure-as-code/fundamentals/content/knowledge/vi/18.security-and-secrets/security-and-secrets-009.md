# Bảo vệ máy chạy tự động và cấu hình đến từ nguồn không tin cậy

Quy trình Infrastructure as Code (IaC) thường chạy trong CI/CD trên các máy runner hoặc agent tự động. Những máy này có thể đọc mã nguồn, tải provider và module, truy cập backend state, gọi API cloud và sử dụng thông tin xác thực để tạo hoặc thay đổi hạ tầng. Nếu một pull request, tệp cấu hình hoặc dependency đến từ nguồn không đáng tin cậy được thực thi trong cùng môi trường có quyền triển khai, người gửi thay đổi có thể tìm cách lấy credential, sửa artifact hoặc khiến pipeline thực hiện thao tác ngoài ý muốn.

Vì vậy, bảo vệ IaC không chỉ là giữ bí mật trong secret manager. Cần xác định ranh giới tin cậy giữa mã được review và mã chưa được tin cậy; cô lập runner; cấp danh tính với quyền tối thiểu; xác minh cấu hình và dependency; kiểm soát plan cùng artifact; bảo vệ state, log và cache; đồng thời thu hồi môi trường thực thi sau mỗi job.

Trong module DEVOPS_IAC_FUNDAMENTALS, các kiểm soát này giúp quy trình CI/CD có thể kiểm tra thay đổi từ nhiều nguồn mà không vô tình trao quyền truy cập production cho mã chưa được xác minh.

## 1. Xác định ranh giới tin cậy của pipeline IaC

Một pipeline IaC thường nhận dữ liệu từ nhiều nguồn:

- Mã Terraform hoặc công cụ IaC trong repository.
- Pull request từ thành viên nội bộ, fork hoặc repository bên ngoài.
- Tệp biến, tham số workflow và biến môi trường.
- Provider, module, image, script và package tải từ registry hoặc Git.
- Backend state, data source và API của nền tảng.
- Artifact plan, cache và kết quả từ job trước.
- Lệnh hoặc script được gọi trong quá trình validate, plan, apply và cleanup.

Không phải mọi nguồn đều có cùng mức độ tin cậy. Một nhánh đã được bảo vệ và review có thể được phép chạy pipeline triển khai theo chính sách. Một pull request từ fork hoặc một module mới chưa được review cần được xem là dữ liệu và mã không đáng tin cậy.

Ranh giới quan trọng nhất là quyền thực thi. Mã không đáng tin cậy có thể chạy lệnh trong runner nếu workflow gọi script của repository, cài dependency hoặc thực thi test. Khi đó, mã có thể đọc những tệp và biến môi trường mà tiến trình runner được phép truy cập, gọi mạng hoặc thay đổi workspace. Nếu runner đang giữ credential cloud, token registry hay quyền đọc state, những thông tin đó có nguy cơ bị lộ.

### 1.1. Phân loại nguồn thay đổi

| Nguồn | Mức tin cậy mặc định | Cách xử lý |
| --- | --- | --- |
| Pull request từ nhánh nội bộ đã xác thực | Chưa được tin cậy hoàn toàn cho tới khi review | Chạy kiểm tra trong runner cô lập; chưa cấp quyền apply production |
| Pull request từ fork hoặc người đóng góp bên ngoài | Không đáng tin cậy | Không cấp secret hoặc credential ghi; giới hạn quyền, mạng và artifact |
| Commit đã merge vào nhánh được bảo vệ | Có thể được tin cậy theo chính sách review | Cho phép pipeline triển khai với danh tính và approval gate phù hợp |
| Provider hoặc module mới | Chưa được xác minh | Kiểm tra nguồn, phiên bản, checksum hoặc ref bất biến và thay đổi trong review |
| Tệp biến do người dùng gửi | Dữ liệu đầu vào không đáng tin cậy | Kiểm tra kiểu, miền giá trị, kích thước và quyền sử dụng |
| Artifact do job không đáng tin cậy tạo | Không đáng tin cậy | Không dùng trực tiếp làm đầu vào cho apply có quyền cao |

Việc một commit nằm trong repository nội bộ không tự động làm mọi tệp trong đó đáng tin cậy. Workflow có thể được sửa trong pull request, script có thể được thay đổi và dependency có thể được thay thế. Cần đánh giá cả nguồn mã lẫn quyền của job sẽ thực thi mã đó.

## 2. Cô lập runner và agent thực thi

Runner là máy hoặc môi trường thực thi job CI/CD. Nếu nhiều job không cùng mức tin cậy chạy trên một runner, workspace, tiến trình nền, cache hoặc credential còn sót lại có thể tạo đường truy cập chéo.

### 2.1. Ưu tiên runner dùng một lần

Với job xử lý mã không đáng tin cậy, ưu tiên runner ephemeral: tạo môi trường cho một job, thực hiện công việc rồi hủy môi trường. Mỗi job nên có workspace, filesystem và danh tính riêng.

Lợi ích của runner dùng một lần:

- Giảm nguy cơ job sau đọc được file hoặc credential của job trước.
- Hạn chế tiến trình nền hoặc công cụ bị cài thêm tồn tại lâu dài.
- Giảm rủi ro cache bị đầu độc giữa các nhánh hoặc repository.
- Giúp việc dọn dẹp có thể xác định bằng vòng đời máy thực thi.
- Hỗ trợ truy vết job nào đã sử dụng runner và quyền nào được cấp.

Nếu dùng runner tự quản lý lâu dài, cần xóa workspace, thu hồi credential, kết thúc tiến trình, xóa dữ liệu tạm và kiểm tra trạng thái máy sau mỗi job. Chỉ xóa thư mục làm việc là chưa đủ nếu job có thể ghi vào thư mục dùng chung, dịch vụ nền hoặc cache ở vị trí khác.

### 2.2. Không dùng chung runner đặc quyền với mã không tin cậy

Runner triển khai production thường có quyền ghi tài nguyên, đọc state hoặc truy cập secret. Không nên dùng cùng runner hoặc cùng pool có thể truy cập đó để chạy pull request từ fork hay mã chưa được review.

Có thể tách thành các pool:

- Runner kiểm tra mã không tin cậy: không có secret triển khai, quyền cloud bị giới hạn, mạng ra ngoài được kiểm soát.
- Runner kiểm thử tích hợp: chỉ có quyền vào account hoặc project thử nghiệm, state riêng và quota giới hạn.
- Runner triển khai: chỉ nhận commit từ nhánh được bảo vệ hoặc workflow đã qua approval; có danh tính ngắn hạn và quyền đúng môi trường.

Tách pool cần đi cùng ranh giới hạ tầng và danh tính thực tế. Chỉ đặt nhãn runner khác nhau nhưng dùng chung máy, tài khoản hệ điều hành, socket container hoặc credential sẽ không tạo ra cô lập hiệu quả.

### 2.3. Hạn chế quyền của tiến trình

Runner nên chạy dưới tài khoản không có quyền quản trị nếu không cần thiết. Container hoặc VM thực thi job không nên được cấp quyền đặc biệt, quyền truy cập Docker socket của host hoặc mount các thư mục chứa dữ liệu nhạy cảm.

Các kiểm soát thường dùng:

- Chạy bằng user không đặc quyền.
- Giới hạn CPU, bộ nhớ, dung lượng đĩa và thời gian job.
- Không mount thư mục home hoặc credential của host vào container không tin cậy.
- Không bật privileged mode trừ khi có nhu cầu được đánh giá và phê duyệt.
- Tách filesystem và namespace giữa các job.
- Hạn chế khả năng tạo tiến trình nền tồn tại sau job.
- Cập nhật image runner, hệ điều hành và công cụ bảo mật theo lịch.

Container giúp đóng gói môi trường nhưng không tự tạo ranh giới bảo mật mạnh nếu cấu hình chia sẻ host quá rộng. Với mã có mức rủi ro cao, VM hoặc sandbox chuyên dụng có thể tạo lớp cô lập tốt hơn.

## 3. Cấp danh tính và credential theo nguyên tắc tối thiểu

Job IaC thường cần xác thực để đọc state, truy vấn provider hoặc thay đổi tài nguyên. Credential dài hạn được lưu trong runner hoặc biến môi trường làm tăng hậu quả nếu job bị chiếm quyền.

### 3.1. Ưu tiên danh tính ngắn hạn

Khi nền tảng hỗ trợ, nên dùng workload identity hoặc cơ chế liên kết danh tính của CI với cloud để nhận token ngắn hạn. Runner xác thực theo danh tính job, repository, branch hoặc môi trường đã được cho phép; nền tảng cấp credential có thời hạn thay vì dùng access key tĩnh lâu dài.

Chính sách liên kết danh tính nên kiểm tra các thuộc tính như:

- Repository hoặc project được phép.
- Nhánh hoặc tag được bảo vệ.
- Workflow hoặc môi trường triển khai.
- Audience và issuer hợp lệ.
- Thời hạn token và phạm vi role.

Không nên cho phép mọi nhánh hoặc mọi workflow trong một tổ chức nhận cùng role production. Nếu một pull request có thể thay đổi workflow và vẫn nhận credential đặc quyền, ranh giới tin cậy đã bị phá vỡ.

### 3.2. Tách quyền theo giai đoạn

Một pipeline không cần cùng một quyền cho tất cả bước:

| Giai đoạn | Quyền thường cần | Quyền cần tránh |
| --- | --- | --- |
| Checkout và static check | Đọc repository và công cụ kiểm tra | Quyền ghi hạ tầng hoặc đọc secret production |
| Validate và kiểm tra policy | Đọc cấu hình, dependency đã cho phép | Quyền apply hoặc destroy |
| Plan thử nghiệm | Đọc tài nguyên trong account thử nghiệm; quyền đọc backend thử nghiệm nếu cần | Quyền ghi production |
| Review và approval | Đọc bản tóm tắt plan đã được bảo vệ | Quyền trực tiếp sửa state hoặc tài nguyên |
| Apply | Quyền ghi đúng phạm vi môi trường được phê duyệt | Quyền quản trị toàn account nếu không cần |
| Cleanup | Quyền thu hồi tài nguyên thuộc môi trường kiểm thử cụ thể | Quyền xóa tài nguyên dùng chung hoặc production |

Provider có thể cần quyền đọc để tạo plan, nhưng plan không nhất thiết cần quyền ghi tài nguyên. Quyền đọc state cũng có thể tiết lộ dữ liệu nhạy cảm; do đó, read-only không đồng nghĩa với không có rủi ro.

### 3.3. Không truyền credential qua đầu vào không đáng tin cậy

Không để dữ liệu do pull request cung cấp quyết định role, account, backend hoặc secret mà job sử dụng. Ví dụ, không lấy tên role cloud hoặc đường dẫn backend từ một biến tùy ý trong tệp cấu hình của pull request rồi dùng trực tiếp để xác thực.

Các giá trị nhạy cảm cần được xác định từ cấu hình workflow được bảo vệ hoặc chính sách phía nền tảng. Nếu đầu vào yêu cầu lựa chọn môi trường, hãy ánh xạ qua danh sách cho phép và kiểm tra lại ở phía job triển khai.

## 4. Bảo vệ workflow khỏi thay đổi từ pull request

Trong nhiều hệ thống CI, workflow được định nghĩa bằng tệp trong repository. Pull request có thể sửa cả mã IaC lẫn workflow gọi lệnh. Nếu job có quyền truy cập secret, thay đổi workflow có thể khiến secret bị in ra log hoặc gửi ra ngoài.

### 4.1. Tách workflow kiểm tra và workflow triển khai

Workflow kiểm tra pull request nên:

- Chạy các bước static check và validate cần thiết.
- Không sử dụng secret production.
- Không có quyền ghi state hoặc apply.
- Chạy trong runner riêng cho mã không đáng tin cậy.
- Giới hạn quyền token repository ở mức đọc nếu có thể.
- Chỉ tạo artifact kiểm tra không chứa credential.

Workflow triển khai nên được kích hoạt từ nhánh được bảo vệ hoặc quy trình phát hành đã được phê duyệt. Nó cần dùng định nghĩa workflow đáng tin cậy, xác minh commit và nhận approval gate trước khi cấp credential ghi.

### 4.2. Kiểm soát thay đổi workflow và mã IaC

Các tệp workflow, cấu hình backend, policy, script triển khai và module dùng chung cần được bảo vệ bằng review bắt buộc. Có thể dùng branch protection, CODEOWNERS hoặc quy tắc tương đương để yêu cầu nhóm sở hữu xem xét thay đổi nhạy cảm.

Những thay đổi cần review chuyên trách gồm:

- Tệp workflow hoặc script chạy trên runner.
- Cấu hình role, trust policy và quyền cloud.
- Backend, workspace hoặc state key.
- Provider source, version constraint và module source.
- Quy tắc cấp secret hoặc biến môi trường.
- Cấu hình mạng, runner image và cache.
- Lệnh apply, destroy, import hoặc state manipulation.

Review cần xem cả nội dung thay đổi lẫn tác động của nó đối với quyền thực thi. Một dòng sửa trong workflow có thể làm thay đổi toàn bộ ranh giới tin cậy.

### 4.3. Token repository có phạm vi tối thiểu

Token tự động của CI thường có thể đọc hoặc ghi repository, tạo release, sửa trạng thái pull request hoặc tải artifact. Chỉ bật quyền cần thiết cho từng workflow. Job kiểm tra mã không cần quyền ghi nội dung repository hoặc tạo token có quyền quản trị.

Nếu workflow cần cập nhật trạng thái kiểm tra, cấp đúng permission cho thao tác đó. Tránh dùng token cá nhân hoặc token tổ chức có quyền rộng để thay cho danh tính job.

## 5. Xem cấu hình và biến đầu vào là dữ liệu không đáng tin cậy

Tệp cấu hình IaC có thể được chỉnh sửa bởi người đóng góp. Dù HCL hoặc YAML không tự động tương đương với shell script, cấu hình vẫn có thể điều khiển tài nguyên, provider, module, data source, backend và các script được gọi.

### 5.1. Kiểm tra kiểu và miền giá trị

Đầu vào nên có kiểu dữ liệu, validation và giới hạn rõ ràng. Ví dụ, một biến môi trường chỉ nên nhận một trong các giá trị đã định nghĩa; số lượng máy chủ cần nằm trong giới hạn; CIDR cần thuộc dải được phép; tên resource cần tuân thủ quy tắc đặt tên.

Ví dụ:

~~~hcl
variable "environment" {
  type = string

  validation {
    condition     = contains(["dev", "test", "staging"], var.environment)
    error_message = "Environment phải thuộc danh sách được cho phép."
  }
}

variable "instance_count" {
  type    = number
  default = 1

  validation {
    condition     = var.instance_count >= 1 && var.instance_count <= 5
    error_message = "Instance count phải nằm trong khoảng từ 1 đến 5."
  }
}
~~~

Validation trong module giúp phát hiện giá trị sai sớm. Tuy nhiên, không nên chỉ dựa vào validation do pull request tự sửa. Những giới hạn bảo mật quan trọng cần được áp dụng thêm bằng policy hoặc kiểm soát phía nền tảng.

### 5.2. Kiểm soát backend và đích triển khai

Không để tệp biến từ nguồn không tin cậy tự chọn backend, workspace, subscription, account hoặc project có quyền cao. Những giá trị định tuyến triển khai cần đến từ cấu hình được bảo vệ và được xác minh trước khi chạy.

Một job nên hiển thị định danh môi trường đích theo cách an toàn trước khi plan và xác minh nó khớp với môi trường được yêu cầu. Nếu giá trị không khớp, pipeline phải dừng trước khi đọc state hoặc gọi API ghi.

### 5.3. Tránh shell injection khi dùng giá trị đầu vào

Giá trị biến có thể được dùng trong script, lệnh shell hoặc công cụ bên ngoài. Nếu ghép trực tiếp dữ liệu người dùng vào chuỗi lệnh, ký tự đặc biệt có thể làm thay đổi cách shell phân tích lệnh.

Nên:

- Truyền dữ liệu qua tham số được quote đúng theo shell.
- Dùng file input có schema thay vì tạo câu lệnh từ chuỗi không tin cậy.
- Không dùng eval hoặc thực thi nội dung biến như mã.
- Giới hạn lựa chọn bằng allowlist.
- Kiểm tra độ dài, ký tự và định dạng trước khi chuyển sang công cụ khác.
- Tách dữ liệu khỏi câu lệnh thực thi.

Không nên giả định rằng một giá trị đã qua Terraform variable validation sẽ an toàn khi đưa vào shell, SQL, template hoặc API khác. Mỗi ngữ cảnh có quy tắc escaping và validation riêng.

## 6. Bảo vệ provider, module và công cụ phụ thuộc

Terraform init có thể tải provider và module, sau đó công cụ có thể thực thi provider plugin trong quá trình plan hoặc apply. Vì vậy, dependency là một phần của bề mặt tấn công.

### 6.1. Khóa provider và xác minh nguồn

Tệp .terraform.lock.hcl ghi nhận lựa chọn provider và checksum để giúp các lần init sử dụng cùng phiên bản đã chọn và xác minh gói tải xuống theo checksum được lưu. Cần commit lock file và dùng chế độ chỉ đọc trong pipeline triển khai khi phù hợp:

~~~bash
terraform init -lockfile=readonly
~~~

Khi nâng cấp provider, thực hiện trong thay đổi riêng, review nguồn, version constraint, checksum và ghi chú phát hành. Không tự động chạy init upgrade trong job xử lý pull request không đáng tin cậy rồi dùng provider vừa tải để truy cập production.

Lock file không khóa phiên bản module theo cách tương tự provider. Với module, nên dùng version cố định từ registry hoặc ref Git bất biến đã được review. Tránh dùng nhánh thay đổi liên tục cho môi trường triển khai quan trọng.

### 6.2. Kiểm tra script và module nguồn ngoài

Trước khi sử dụng module hoặc script mới:

- Xác minh tổ chức hoặc nguồn phát hành.
- Kiểm tra repository, tag hoặc version.
- Review thay đổi và dependency bắc cầu.
- Kiểm tra script provisioner, local-exec, external data source và lệnh được gọi.
- Xác định module cần quyền truy cập nào và có thể đọc dữ liệu nào.
- Thử trong môi trường cô lập trước khi cho phép dùng ở production.

Một module có thể gọi nhiều module con hoặc provider khác. Review chỉ source module ở lớp ngoài mà không xem dependency bắc cầu có thể bỏ sót mã được thực thi.

### 6.3. Pin image và công cụ runner

Image runner, Terraform CLI, linter, policy engine và các công cụ phụ trợ cần có phiên bản được quản lý. Với image container, có thể pin bằng digest để tránh tag thay đổi trỏ tới nội dung khác.

Việc nâng cấp công cụ cần được kiểm thử và review như một thay đổi dependency. Runner image mới có thể thay đổi chứng thư, package, shell hoặc công cụ đã cài, từ đó làm thay đổi hành vi pipeline.

## 7. Cô lập quyền truy cập backend và state

State có thể chứa ID, cấu hình và giá trị nhạy cảm của tài nguyên. Job không đáng tin cậy không nên có quyền đọc state production chỉ để tạo plan cho pull request.

### 7.1. Tách state theo môi trường

Dùng backend hoặc state key riêng cho từng môi trường, đồng thời cấp quyền đọc/ghi theo vai trò. Môi trường kiểm thử nên có state riêng, tài khoản hoặc project riêng và tài nguyên giới hạn.

Terraform workspace có thể phân tách state logic, nhưng nếu các workspace cùng dùng một backend và cùng credential rộng thì chưa tạo ra ranh giới bảo mật đầy đủ. Cần xét quyền backend, account và danh tính cloud thực tế.

### 7.2. Kiểm soát quyền đọc và ghi

Job plan có thể cần đọc state và API. Job apply cần quyền ghi tài nguyên và state. Tách hai vai trò giúp giảm khả năng một pull request lấy được quyền triển khai.

Tuy nhiên, state read-only vẫn có thể chứa secret. Nếu job không tin cậy có thể đọc state, mã trong job có thể tìm cách xuất dữ liệu đó. Vì vậy, không cấp quyền đọc state production cho workflow không đáng tin cậy.

### 7.3. State locking và chống thao tác đồng thời

Backend cần hỗ trợ cơ chế locking hoặc một cơ chế điều phối tương đương để tránh nhiều job cùng ghi state. Không chia sẻ state giữa các job thử nghiệm không liên quan. Không xóa lock thủ công nếu chưa xác minh tiến trình đang giữ lock đã dừng.

## 8. Bảo vệ plan, artifact và luồng phê duyệt

Plan file là đầu vào có ảnh hưởng trực tiếp tới thao tác apply. Nó có thể chứa thông tin nhạy cảm và có thể bị thay thế nếu artifact không được bảo vệ.

### 8.1. Không tin artifact chỉ vì nó được tạo trong CI

Một artifact do job chạy mã không đáng tin cậy tạo ra không tự động an toàn để đưa vào job triển khai. Job nguồn có thể bị sửa để thay nội dung artifact, đính kèm tệp khác hoặc cố gắng làm lộ dữ liệu.

Job apply cần xác minh:

- Artifact đến từ workflow và run được phép.
- Artifact gắn với đúng commit đã được review.
- Môi trường, backend và workspace khớp mục tiêu.
- Phiên bản Terraform và provider tương ứng.
- Plan chưa bị thay đổi sau khi review.
- Approval gate áp dụng cho đúng plan và môi trường.

Lưu artifact trong kho có quyền truy cập hạn chế, thời hạn lưu giữ phù hợp và khả năng truy vết. Nếu không thể chứng minh nguồn gốc và tính toàn vẹn của plan, cần tạo plan mới trong workflow đáng tin cậy và review lại.

### 8.2. Không dùng lại plan sai ngữ cảnh

Saved plan gắn với cấu hình, state và môi trường tại thời điểm tạo. Không dùng plan của staging để apply production hoặc dùng plan của commit cũ sau khi mã đã thay đổi.

Nếu state thay đổi khiến plan stale, Terraform có thể từ chối áp dụng. Khi đó cần tạo plan mới, kiểm tra diff và xin phê duyệt lại. Không tự động tạo plan mới rồi apply mà không có bước review.

### 8.3. Phân tách plan và apply

Trong pipeline production, có thể tạo plan trong job kiểm tra có quyền đọc giới hạn, sau đó chờ approval gate và apply đúng saved plan bằng danh tính triển khai. Cách phân tách này chỉ an toàn nếu artifact, commit, state và workflow đều được bảo vệ; nếu job plan không đáng tin cậy có thể kiểm soát artifact, job apply không nên tin kết quả của nó.

## 9. Bảo vệ log, cache và dữ liệu tạm

Runner và pipeline thường tạo log, cache, plan file, state backup, file biến và kết quả kiểm tra. Đây là các vị trí có thể lưu lại dữ liệu nhạy cảm hoặc mã độc.

### 9.1. Log không được chứa secret

Tránh:

- In toàn bộ biến môi trường.
- Bật shell trace khi lệnh có thể chứa credential.
- In response body hoặc JSON có giá trị nhạy cảm.
- In nội dung state, plan hoặc file biến vào log công khai.
- Ghi token vào URL, thông báo lỗi hoặc tham số dòng lệnh.

Masking của nền tảng CI chỉ là lớp hỗ trợ. Nó có thể không nhận ra secret đã được biến đổi, chia nhỏ hoặc mã hóa. Thiết kế pipeline cần tránh đưa secret vào log ngay từ đầu.

### 9.2. Cache có thể bị đầu độc

Cache dependency giúp tăng tốc nhưng nếu dùng chung giữa job tin cậy và không tin cậy, một job có thể ghi nội dung độc hại để job khác sử dụng sau đó.

Nên:

- Tách cache theo repository, trust level, branch hoặc loại runner.
- Không dùng cache có thể ghi từ pull request bên ngoài cho job triển khai.
- Xác minh checksum và nguồn dependency sau khi khôi phục cache.
- Không cache credential, state hoặc plan nhạy cảm.
- Xóa cache khi nghi ngờ bị đầu độc.

### 9.3. Xử lý file tạm và artifact

Plan, file biến, credential tạm và log chẩn đoán cần có quyền truy cập hạn chế và thời hạn lưu giữ rõ ràng. Runner ephemeral giúp giảm dữ liệu còn sót lại; runner lâu dài cần quy trình xóa và kiểm tra sau job.

Không nên lưu state hoặc plan trong artifact công khai để tiện debug. Nếu cần điều tra, tạo bản sao đã lọc dữ liệu nhạy cảm và chia sẻ qua kho có kiểm soát.

## 10. Giới hạn mạng và khả năng truy cập ra ngoài

Mã chạy trên runner có thể gọi endpoint mạng. Nếu runner có thể truy cập metadata service, backend state, API cloud hoặc hệ thống nội bộ, mã không đáng tin cậy có thể tìm cách sử dụng những đường truy cập đó.

Các kiểm soát có thể áp dụng:

- Chỉ cho phép runner truy cập registry và API cần thiết.
- Chặn hoặc hạn chế truy cập mạng nội bộ không liên quan.
- Bảo vệ cloud metadata endpoint và ngăn truy cập từ container không được phép.
- Dùng proxy hoặc egress gateway có log và allowlist.
- Không cấp quyền truy cập vào mạng production cho job kiểm tra pull request.
- Tách endpoint quản trị khỏi mạng mà mã không tin cậy có thể truy cập.

Không nên dựa duy nhất vào việc che biến môi trường. Nếu runner có quyền truy cập mạng hoặc metadata endpoint để lấy credential, mã chạy trong runner có thể tìm cách gọi những endpoint đó. Cần bảo vệ cả danh tính lẫn đường mạng.

## 11. Chính sách bảo mật cho plan và cấu hình

Policy as code có thể kiểm tra cấu hình và plan trước khi apply. Những quy tắc phù hợp gồm:

- Không cho phép tài nguyên production mở cổng quản trị ra Internet.
- Yêu cầu mã hóa storage và database theo chuẩn.
- Cấm public access ngoài ngoại lệ được phê duyệt.
- Giới hạn vùng, loại máy và kích thước tài nguyên.
- Yêu cầu tag owner, environment và cost center.
- Chặn thay đổi IAM cấp quyền quản trị rộng.
- Chặn thao tác destroy tài nguyên được bảo vệ nếu chưa có phê duyệt đặc biệt.
- Không cho phép backend production được chọn từ input không tin cậy.

Policy cần được lưu ở nguồn được bảo vệ và có quyền sở hữu rõ ràng. Nếu pull request có thể sửa hoặc vô hiệu hóa policy được dùng để kiểm tra chính pull request đó, kiểm soát không còn độc lập.

Một cách thiết kế là chạy policy engine từ phiên bản đã được phê duyệt hoặc một repository riêng có quyền bảo vệ cao hơn mã đang được kiểm tra. Kết quả policy cần liên kết với plan và commit.

## 12. Quy trình tham khảo cho pull request không đáng tin cậy

Một luồng kiểm tra an toàn có thể thực hiện:

1. Nhận sự kiện pull request và xác định nguồn, repository, nhánh, commit.
2. Chạy trên runner ephemeral dành riêng cho mã không tin cậy.
3. Checkout commit cần kiểm tra nhưng không tải credential triển khai.
4. Chạy format, validate và các static check bằng công cụ đã pin.
5. Kiểm tra cấu hình, module source và provider source theo allowlist.
6. Nếu cần plan, dùng account thử nghiệm, state riêng và danh tính chỉ đọc giới hạn.
7. Chạy policy check độc lập từ nguồn được bảo vệ.
8. Lưu kết quả kiểm tra đã loại secret; hạn chế quyền truy cập artifact.
9. Hủy runner, workspace, token và dữ liệu tạm sau job.

Không cấp credential production, state production hoặc quyền ghi hạ tầng cho luồng này. Nếu bài kiểm tra cần triển khai tài nguyên thật, dùng môi trường sandbox riêng với quota và TTL.

~~~mermaid
flowchart TD
    A["Pull request hoặc cấu hình ngoài"] --> B["Xác định nguồn và mức tin cậy"]
    B --> C["Runner ephemeral, không có secret production"]
    C --> D["Checkout và static checks"]
    D --> E["Kiểm tra dependency và policy được bảo vệ"]
    E --> F{"Cần plan thử nghiệm?"}
    F -->|Không| G["Lưu kết quả kiểm tra an toàn"]
    F -->|Có| H["Sandbox, state riêng, quyền giới hạn"]
    H --> I["Plan và policy review"]
    I --> G
    G --> J["Hủy runner và credential tạm"]
    J --> K["Chờ review và merge"]
    K --> L["Workflow triển khai đáng tin cậy"]
    L --> M["Approval và apply theo môi trường"]
~~~

## 13. Quy trình triển khai từ nguồn đã được tin cậy

Sau khi thay đổi được review và merge vào nhánh được bảo vệ, pipeline triển khai có thể:

1. Xác minh commit và nguồn kích hoạt.
2. Dùng runner triển khai riêng, sạch và được cập nhật.
3. Lấy danh tính ngắn hạn qua workload identity.
4. Xác minh account, project, backend, workspace và state key.
5. Khởi tạo provider từ lock file ở chế độ chỉ đọc.
6. Tạo plan và chạy policy check.
7. Lưu plan trong artifact bảo vệ, gắn với commit và môi trường.
8. Chờ approval gate theo mức rủi ro.
9. Kiểm tra plan còn hợp lệ và dùng đúng artifact đã duyệt.
10. Apply bằng quyền tối thiểu.
11. Xác minh tài nguyên, policy và dịch vụ.
12. Thu hồi credential và runner; lưu bằng chứng triển khai theo chính sách.

Nếu mã thay đổi sau khi plan được review, phải tạo plan mới và review lại. Nếu workflow, provider hoặc module thay đổi, cần xác định liệu thay đổi đó ảnh hưởng đến bằng chứng đã phê duyệt hay không.

## 14. Xử lý khi nghi ngờ runner hoặc credential bị xâm phạm

Nếu phát hiện job chạy mã lạ, log có secret hoặc runner có dấu hiệu bị kiểm soát, cần ngăn sự cố lan rộng:

1. Dừng job và cô lập runner khỏi mạng, backend và API cloud.
2. Thu hồi hoặc vô hiệu hóa token, credential và session có thể đã bị lộ.
3. Xác định các secret và state mà job có thể đã đọc.
4. Kiểm tra audit log của cloud, repository, registry, secret manager và backend.
5. Xác định artifact, cache hoặc image có thể bị thay đổi.
6. Hủy runner và tạo lại từ image sạch đã xác minh.
7. Luân chuyển secret và credential theo phạm vi ảnh hưởng.
8. Kiểm tra tài nguyên hạ tầng có bị thay đổi ngoài plan hay không.
9. Tạo lại plan từ commit đáng tin cậy sau khi đã xác minh state và môi trường.
10. Ghi nhận sự cố, nguyên nhân và biện pháp ngăn tái diễn.

Không nên chỉ xóa log hoặc tạo runner mới rồi tiếp tục triển khai. Cần xác định liệu credential, state, artifact hoặc tài nguyên đã bị truy cập và thay đổi hay chưa.

## 15. Checklist bảo vệ runner và cấu hình không đáng tin cậy

- Job xử lý pull request ngoài có chạy trên runner riêng hoặc ephemeral không?
- Runner có dùng chung workspace, cache, socket hoặc credential với job đặc quyền không?
- Job không tin cậy có thể đọc secret hoặc state production không?
- Danh tính cloud có thời hạn ngắn và phạm vi quyền tối thiểu không?
- Role được cấp có ràng buộc repository, branch, workflow và môi trường không?
- Workflow, backend, policy và script triển khai có được bảo vệ review không?
- Input có kiểu, validation, allowlist và giới hạn hợp lý không?
- Giá trị đầu vào có được quote và truyền an toàn cho shell hoặc công cụ ngoài không?
- Provider, module, image và công cụ có nguồn, phiên bản và tính toàn vẹn được xác minh không?
- Artifact plan có liên kết với commit, môi trường và workflow đáng tin cậy không?
- Log, cache, state và file tạm có được bảo vệ và giới hạn thời gian lưu không?
- Mạng runner có bị giới hạn theo nhu cầu thực tế không?
- Runner và credential có được thu hồi sau mỗi job không?
- Có quy trình phản ứng khi runner hoặc credential bị xâm phạm không?

## Kết luận

Bảo vệ quy trình IaC tự động bắt đầu bằng việc phân loại nguồn thay đổi và xác định quyền mà mã có thể nhận khi chạy. Pull request hoặc cấu hình chưa được tin cậy cần được kiểm tra trong runner cô lập, không có credential production và chỉ có quyền tối thiểu. Provider, module, image, workflow, backend và artifact cũng cần được xác minh vì chúng đều có thể ảnh hưởng tới lệnh mà runner thực thi và tài nguyên mà pipeline quản lý.

Một pipeline an toàn tách luồng kiểm tra khỏi luồng triển khai, dùng danh tính ngắn hạn, bảo vệ state và plan, giới hạn mạng, log và cache, áp dụng policy từ nguồn được bảo vệ và thu hồi runner sau job. Khi thay đổi đã được review, workflow triển khai chỉ apply plan gắn với đúng commit và môi trường đã được phê duyệt. Những ranh giới này giúp nhóm tiếp nhận đóng góp từ nhiều nguồn mà vẫn kiểm soát được quyền truy cập, tính toàn vẹn và vòng đời hạ tầng.
