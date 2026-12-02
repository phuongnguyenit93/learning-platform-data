# Bảo vệ state bằng mã hóa, phân quyền, versioning và chính sách lưu giữ

## Mục tiêu

Terraform state ánh xạ các địa chỉ resource trong cấu hình với tài nguyên thật và lưu những thuộc tính cần thiết cho các lần plan/apply tiếp theo. State có thể chứa thông tin định danh, cấu hình mạng, endpoint, mật khẩu hoặc token do provider ghi nhận. Vì vậy, bảo vệ state là một phần của bảo vệ hạ tầng: người không có quyền đọc state có thể thu thập thông tin nội bộ hoặc lấy secret; người có quyền ghi sai phạm vi có thể làm hỏng state và ảnh hưởng đến vòng đời tài nguyên.

Bài học thuộc module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM`. Module hướng dẫn thực hành quản lý hạ tầng bằng Terraform và HCL, từ provider, resource, module đến quy trình `plan`/`apply` và đồ thị phụ thuộc; đồng thời giúp bạn bảo vệ state, sử dụng backend và khóa, phát hiện drift, kiểm thử thay đổi và tích hợp CI/CD để triển khai hạ tầng có kiểm soát. Trong chương `Backend và khóa state`, bài này tập trung vào bốn lớp bảo vệ: mã hóa dữ liệu khi truyền và lưu, phân quyền truy cập tối thiểu, versioning/backup để phục hồi, và chính sách lưu giữ phù hợp với nhu cầu vận hành lẫn bảo mật.

Sau khi hoàn thành, bạn có thể:

- Giải thích vì sao Terraform state cần được bảo vệ như dữ liệu nhạy cảm.
- Phân biệt mã hóa khi truyền với mã hóa khi lưu.
- Thiết kế quyền truy cập backend theo nguyên tắc least privilege.
- Sử dụng versioning và backup để khôi phục state khi có sự cố.
- Xây dựng chính sách retention cho state versions, backup và plan artifacts.
- Phân biệt encryption, access control, versioning và state locking.
- Thiết kế quy trình CI/CD truy cập state bằng identity riêng và có audit.
- Xử lý phục hồi state theo quy trình có kiểm soát, tránh ghi đè state đang đúng.

## Vì sao cần bảo vệ Terraform state?

State không chỉ là danh sách ID tài nguyên. Tùy provider và resource, state có thể chứa các thuộc tính được đọc từ API hoặc giá trị được gửi khi tạo resource. Những dữ liệu này có thể gồm:

- ID tài khoản, tên project, tên bucket, tên cluster và resource address.
- Private IP, hostname nội bộ, CIDR, endpoint và cấu hình network.
- Thông tin cấu hình database, user, connection string hoặc credential.
- Secret, token, certificate hoặc giá trị bootstrap do provider lưu lại.
- Output của root module và dữ liệu được đọc từ data source.

Đánh dấu `sensitive = true` giúp che giá trị trong một số đầu ra CLI, nhưng không tự mã hóa state hoặc ngăn giá trị được lưu. Saved plan, state backup và các phiên bản object cũ cũng có thể chứa dữ liệu nhạy cảm. Vì vậy, mọi bản sao state và plan cần được bảo vệ với mức độ tương đương dữ liệu gốc.

Một sự cố state có thể ảnh hưởng theo hai hướng. Rò rỉ confidentiality làm lộ dữ liệu và secret; mất integrity hoặc availability có thể khiến Terraform không còn ánh xạ đúng resource, tạo đề xuất thay thế/xóa ngoài ý muốn hoặc không thể triển khai thay đổi. Thiết kế bảo vệ cần xử lý cả ba mục tiêu: bí mật, toàn vẹn và khả dụng.

## Bốn lớp bảo vệ state

| Lớp kiểm soát | Câu hỏi cần trả lời | Biện pháp chính |
|---|---|---|
| Mã hóa | Ai có thể đọc dữ liệu trên đường truyền hoặc khi lưu? | TLS, server-side encryption, mã hóa đĩa và quản lý khóa |
| Phân quyền | Ai được đọc, ghi, khôi phục hoặc xóa state? | IAM/RBAC, least privilege, identity riêng và audit |
| Versioning và backup | Có thể phục hồi phiên bản state trước sự cố không? | Object versioning, backup có kiểm tra và quy trình restore |
| Lưu giữ | Giữ state versions và artifact trong bao lâu? | Retention policy, lifecycle rule, phân loại và xóa an toàn |

Các lớp này bổ sung cho nhau. Mã hóa không thay thế phân quyền; versioning không thay thế backup đã kiểm chứng; locking không che nội dung state; retention quá ngắn có thể làm mất điểm phục hồi, còn retention vô thời hạn làm tăng lượng dữ liệu nhạy cảm cần bảo vệ.

## Mã hóa khi truyền và khi lưu

### Mã hóa khi truyền

Khi Terraform CLI trao đổi state với remote backend, dữ liệu cần được truyền qua kết nối bảo mật TLS. TLS giúp bảo vệ dữ liệu khỏi bị đọc hoặc sửa trên đường truyền giữa client và backend.

Các nguyên tắc cơ bản:

- Dùng endpoint HTTPS/TLS do backend chính thức cung cấp.
- Không tắt kiểm tra chứng chỉ TLS để khắc phục lỗi kết nối.
- Dùng phiên bản TLS và cipher suite được nền tảng hỗ trợ an toàn.
- Tránh proxy hoặc gateway trung gian có thể ghi lại request body chứa state.
- Không truyền state qua HTTP không mã hóa hoặc kênh chia sẻ không được kiểm soát.

TLS chỉ bảo vệ đường truyền. Khi state đã đến backend hoặc được ghi vào đĩa local, cần cơ chế mã hóa khi lưu riêng.

### Mã hóa khi lưu

Remote backend thường cung cấp tùy chọn mã hóa dữ liệu lưu trữ. Ví dụ, S3 backend có thể yêu cầu mã hóa server-side:

```hcl
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "company-terraform-state"
    key          = "network/prod/terraform.tfstate"
    region       = "ap-southeast-1"
    encrypt      = true
    kms_key_id   = "arn:aws:kms:ap-southeast-1:111122223333:key/00000000-0000-0000-0000-000000000000"
    use_lockfile = true
  }
}
```

Đây là ví dụ minh họa. Bucket, KMS key và ARN phải được thay bằng tài nguyên thực tế của tổ chức. Với S3 backend, `encrypt = true` bật server-side encryption; `kms_key_id` chỉ định KMS key khi dùng SSE-KMS. `use_lockfile` bật native S3 state locking và yêu cầu Terraform 1.10 trở lên. IAM policy cần cấp quyền phù hợp cho object state, lock file và KMS key.

Nếu backend hỗ trợ customer-managed key, tổ chức có thể kiểm soát key policy, rotation và audit việc sử dụng khóa. Tuy nhiên, người hoặc role có cả quyền đọc object và quyền giải mã vẫn có thể lấy nội dung state. KMS không thay thế giới hạn quyền truy cập backend.

Với local backend, Terraform không tự cung cấp một lớp mã hóa state tương đương remote service. State file và backup thường là file JSON trong working directory. Hãy lưu chúng trên ổ đĩa mã hóa, giới hạn quyền truy cập hệ điều hành và tránh thư mục đồng bộ cá nhân hoặc thiết bị không được quản lý.

### Kiểm tra chính sách mã hóa ở backend

Không chỉ dựa vào thuộc tính `encrypt = true` trong HCL. Người vận hành cần xác minh chính sách mã hóa thực tế ở dịch vụ lưu trữ:

- Bucket/container có bật encryption mặc định không?
- Có bắt buộc dùng KMS key đã được phê duyệt không?
- Có policy từ chối request không mã hóa hoặc dùng sai key không?
- Key policy có giới hạn ai được encrypt/decrypt không?
- Có audit log cho thao tác đọc object và sử dụng key không?
- Các state versions, backup và replica có cùng mức mã hóa không?

Một backend có thể được cấu hình mã hóa mặc định ở phía dịch vụ dù không ghi rõ mọi thuộc tính trong Terraform. Hãy kiểm tra cấu hình thật của backend và tài liệu nền tảng đang dùng.

## Phân quyền theo nguyên tắc least privilege

Chỉ những người và tiến trình cần thiết mới được đọc hoặc ghi state. Người có quyền đọc state có thể nhìn thấy metadata và secret; người có quyền ghi có thể thay đổi ánh xạ resource, làm gián đoạn quy trình triển khai hoặc tạo điều kiện cho thao tác phá hủy ngoài ý muốn.

Nên tách các quyền:

| Vai trò | Quyền thường cần | Quyền nên hạn chế |
|---|---|---|
| Developer đọc plan | Đọc cấu hình và artifact plan đã được chia sẻ có kiểm soát | Đọc raw state production hoặc ghi state |
| CI job tạo plan | Đọc state, lấy lock và thực hiện các thao tác provider cần cho refresh/plan | Xóa state, thay đổi backend policy hoặc quản trị KMS |
| CI job apply | Đọc/ghi state, lock và quyền thay đổi tài nguyên theo phạm vi được giao | Truy cập state của môi trường không liên quan |
| State/backend administrator | Quản lý bucket, policy, versioning, retention và key | Dùng quyền quản trị để triển khai resource hằng ngày |
| Auditor | Đọc audit log và metadata cần thiết | Đọc secret trong state nếu không cần cho nhiệm vụ |

Tên vai trò chỉ mang tính minh họa; quyền thực tế phụ thuộc backend, provider và kiến trúc CI/CD. Một số backend cần quyền đọc/ghi object, liệt kê prefix và thao tác lock file. Hãy tham chiếu tài liệu backend để cấp đúng quyền, không cấp `AdministratorAccess` chỉ để làm init/plan/apply thành công.

### Phân tách quyền theo môi trường

State development, staging và production nên có phạm vi truy cập riêng. Có thể phân tách theo bucket, container, object key, workspace hoặc backend account, tùy kiến trúc. Không coi workspace là ranh giới bảo mật tự động: nếu nhiều workspace cùng dùng một bucket và role có thể đọc toàn bộ bucket, quyền truy cập vẫn có thể vượt quá một môi trường.

Ví dụ tổ chức S3 key:

```text
terraform-state/
├── dev/network/terraform.tfstate
├── staging/network/terraform.tfstate
└── prod/network/terraform.tfstate
```

Policy cho job production nên chỉ cho phép truy cập prefix production cần thiết, cùng lock object tương ứng. Job development không nên có quyền đọc hoặc ghi state production chỉ vì chúng nằm trong cùng bucket.

### Dùng identity riêng cho CI/CD

Không dùng credential cá nhân của kỹ sư làm identity cố định cho pipeline. Hãy dùng workload identity, OIDC federation, IAM role hoặc service principal có thời hạn và phạm vi quyền phù hợp. Tách identity cho plan và apply nếu mô hình kiểm soát yêu cầu; apply job chỉ được cấp quyền triển khai sau khi approval hợp lệ.

Credential không nên được ghi vào backend block, provider block, file `.tfvars` được commit hoặc command line dễ xuất hiện trong process list. Dùng secret store và cơ chế xác thực của nền tảng chạy.

## Versioning và backup

Versioning giữ lại các phiên bản trước của object state khi state được ghi đè. Điều này giúp khôi phục sau khi state bị ghi sai, bị hỏng hoặc thay đổi ngoài ý muốn. Backup là một bản sao được tạo theo quy trình riêng và có thể được lưu ở vị trí độc lập để tăng khả năng phục hồi.

### S3 object versioning

Với S3 backend, nên bật bucket versioning để giữ các phiên bản object state. Khi Terraform ghi state mới vào cùng key, S3 tạo version mới và có thể giữ version cũ để khôi phục.

Ví dụ cấu hình bucket versioning bằng Terraform ở một stack nền tảng riêng:

```hcl
resource "aws_s3_bucket_versioning" "terraform_state" {
  bucket = aws_s3_bucket.terraform_state.id

  versioning_configuration {
    status = "Enabled"
  }
}
```

Resource trên minh họa cấu hình versioning cho bucket lưu state. Trong thực tế, bucket backend nên được bootstrap và bảo vệ theo quy trình riêng; không nên phụ thuộc vào chính state đang lưu trong bucket để lần đầu tạo bucket đó.

Versioning không tự bảo đảm có thể phục hồi an toàn. Cần biết cách xác định version tốt, ai được phép khôi phục, cách phối hợp với lock và cách xác minh state sau khi phục hồi.

### Versioning ở các backend khác

Các nền tảng có cách triển khai khác nhau:

| Backend | Cơ chế thường dùng | Điểm cần xác minh |
|---|---|---|
| Amazon S3 | Bucket versioning và native lock file | Version history, IAM, KMS, lifecycle và quyền lock object |
| Azure Blob Storage | Blob versioning/soft delete tùy cấu hình storage account | Retention, lease locking, quyền truy cập container và khả năng restore |
| Google Cloud Storage | Object versioning và retention policy của bucket | Version lifecycle, IAM, encryption key và quyền phục hồi |
| HCP Terraform/Terraform Enterprise | State versions được nền tảng quản lý | Quyền workspace, lịch sử state, retention và chính sách tổ chức |

Không giả định mọi backend có cùng khả năng versioning, locking hoặc retention. Kiểm tra cấu hình thực tế và tài liệu của backend được chọn.

### Backup độc lập

Backup bổ sung cho versioning bằng cách tạo bản sao ở vị trí hoặc hệ thống khác. Một quy trình backup tốt cần xác định:

- Tần suất tạo backup và thời điểm trước/sau thay đổi lớn.
- Nơi lưu backup, mã hóa và người có quyền đọc/khôi phục.
- Cách ghi nhận lineage, serial, backend key, workspace và thời điểm tạo.
- Thời gian giữ backup và cách xóa hết bản hết hạn.
- Cách kiểm tra khả năng phục hồi mà không ghi đè state production.

Backup không được coi là hữu ích chỉ vì file đã được tạo. Cần thử phục hồi trong môi trường kiểm tra hoặc theo quy trình diễn tập để biết bản sao có đọc được và có đủ metadata hay không.

## Chính sách lưu giữ state và artifact

Retention policy quy định dữ liệu nào được giữ, giữ bao lâu, khi nào được xóa và ai phê duyệt việc xóa. Với Terraform, chính sách có thể áp dụng cho:

- State hiện tại và các state versions.
- State backup cục bộ hoặc backup độc lập.
- Saved plan file và JSON plan dùng cho policy check.
- Log CI/CD, debug log và artifact build.
- Audit log truy cập backend và KMS.

Không nên áp dụng một thời hạn duy nhất cho mọi loại dữ liệu. State versions cần đủ dài để phục hồi sau lỗi triển khai hoặc phát hiện sai lệch muộn; plan artifact thường chỉ cần tồn tại trong thời gian review/apply và audit ngắn hạn; audit log có thể cần lưu theo chính sách tuân thủ lâu hơn.

Ví dụ một chính sách có thể quy định:

| Loại dữ liệu | Mục đích | Nguyên tắc lưu giữ |
|---|---|---|
| State hiện tại | Vận hành Terraform | Giữ trong suốt vòng đời state; không tự động xóa theo lịch thông thường |
| State versions | Phục hồi lỗi hoặc thao tác nhầm | Giữ số lượng/thời gian đủ cho RPO/RTO và yêu cầu audit |
| Backup độc lập | Khôi phục khi backend gặp sự cố | Lưu theo lịch backup, kiểm tra restore định kỳ và giới hạn quyền |
| Saved plan | Review và apply cùng một kế hoạch | Xóa sau khi hết thời gian phê duyệt/triển khai theo chính sách artifact |
| Debug log | Chẩn đoán sự cố | Chỉ bật khi cần, hạn chế nội dung và thời gian lưu ngắn |
| Audit log | Truy vết ai đã truy cập/thay đổi | Lưu theo yêu cầu bảo mật và tuân thủ của tổ chức |

Các khoảng thời gian cụ thể cần do tổ chức xác định dựa trên yêu cầu pháp lý, vận hành, chi phí và mức độ nhạy cảm. Không tự đặt thời hạn quá ngắn cho state versions production chỉ để tiết kiệm dung lượng.

### Cẩn trọng với lifecycle expiration

Lifecycle rule có thể tự động xóa các state version cũ hoặc artifact hết hạn. Nếu cấu hình quá mạnh, tổ chức có thể mất mọi điểm phục hồi trước khi phát hiện lỗi. Trước khi áp dụng lifecycle expiration, cần kiểm tra:

- Có giữ lại đủ phiên bản gần nhất và các mốc trước thay đổi lớn không?
- Có cần giữ backup riêng ngoài bucket chính không?
- Version đang bị legal hold hoặc yêu cầu audit có bị xóa không?
- Quyền xóa có tách khỏi quyền apply thông thường không?
- Có cảnh báo khi số version giảm bất thường hoặc retention policy bị thay đổi không?

Versioning kết hợp lifecycle cần được thiết kế như một chính sách. Versioning tạo điểm phục hồi; lifecycle xác định điểm nào được giữ và điểm nào hết hạn. Hai cấu hình phải được review cùng nhau.

## State locking bảo vệ điều gì?

State locking giúp ngăn các thao tác ghi đồng thời lên cùng state khi backend hỗ trợ locking. Khi một Terraform operation giữ lock, operation khác trên cùng state phải chờ hoặc thất bại tùy cấu hình timeout. Điều này giảm nguy cơ hai tiến trình cùng cập nhật state và ghi đè kết quả của nhau.

Locking không phải mã hóa và không phải phân quyền. Người có quyền đọc object state vẫn có thể đọc dữ liệu; người có quyền ghi backend ngoài quy trình Terraform vẫn có thể gây hại nếu policy cho phép. Cần kết hợp locking với encryption, IAM/RBAC và audit.

Với S3 backend, Terraform 1.10 trở lên hỗ trợ native lock file bằng `use_lockfile = true`. Backend và phiên bản khác có cơ chế riêng, chẳng hạn Azure Blob lease hoặc locking do dịch vụ quản lý. Không xóa lock file thủ công chỉ vì thấy nó tồn tại; hãy xác minh operation đang chạy và dùng lệnh unlock có kiểm soát khi thực sự gặp stale lock.

## Quy trình phục hồi state có kiểm soát

Khi state bị ghi sai, mất hoặc hỏng, đừng lập tức ghi một bản backup lên backend production. Trước hết cần ngăn các pipeline tiếp tục thay đổi state và xác định nguồn phục hồi phù hợp.

Quy trình đề xuất:

1. **Đóng băng thay đổi:** Tạm dừng các pipeline plan/apply và thông báo cho nhóm đang sử dụng state.
2. **Xác định backend:** Kiểm tra backend, key/path, workspace, account và region để chắc chắn đang xử lý đúng state.
3. **Chọn điểm phục hồi:** Xem timestamp, version ID, lineage và serial của các state versions/backup; chọn bản trước sự cố đã được xác minh.
4. **Tạo bản sao hiện trạng:** Lưu state hiện tại theo quy trình an toàn để có thể quay lại nếu restore sai.
5. **Phục hồi vào khu vực kiểm tra:** Nếu quy trình cho phép, tải bản dự kiến phục hồi vào nơi kiểm tra trước, không ghi đè trực tiếp production.
6. **Kiểm tra tính toàn vẹn:** Xác minh state có thể đọc, đúng lineage, serial hợp lý và chứa các resource address mong đợi.
7. **Thực hiện restore:** Người có thẩm quyền thực hiện thao tác backend/version restore hoặc state operation đã được phê duyệt.
8. **Chạy plan kiểm tra:** Sau khi khôi phục, chạy plan và đọc kỹ mọi create/update/destroy/replace trước khi mở lại pipeline.
9. **Ghi nhận sự cố:** Lưu version đã phục hồi, người thực hiện, thời gian, lý do và kết quả kiểm tra.

Nếu phải dùng `terraform state push`, cần đặc biệt thận trọng: lệnh này ghi state vào backend và có thể ghi đè trạng thái hiện tại. Chỉ dùng khi đã xác minh bản state, backup, lineage/serial và quy trình khóa. Không dùng một state file từ máy cá nhân không rõ nguồn làm bản phục hồi production.

## Kiểm tra bảo vệ state trong CI/CD

Pipeline cần dùng identity riêng và chỉ truy cập backend/state thuộc môi trường đang triển khai. Một quy trình tham khảo:

```text
Checkout commit đã review
        |
        v
Chọn backend, workspace và environment
        |
        v
Lấy identity tạm thời từ workload identity/secret store
        |
        v
terraform init -input=false
        |
        v
terraform plan -input=false -out=tfplan
        |
        v
Review + approval
        |
        v
terraform apply -input=false tfplan
        |
        v
Audit log + retention của artifact
```

Các kiểm soát quan trọng:

- Tách role plan và apply nếu cần giới hạn quyền ghi.
- Giới hạn backend permission theo bucket/key/container/workspace cần thiết.
- Bật mã hóa và state locking theo khả năng backend.
- Bảo vệ saved plan như state vì plan có thể chứa secret.
- Không in `terraform state pull`, `terraform show -json` hoặc `terraform output -json` vào log thông thường.
- Ghi audit log cho truy cập state, thay đổi policy, sử dụng KMS và thao tác restore.
- Kiểm tra retention và cảnh báo khi lifecycle policy bị thay đổi.
- Diễn tập phục hồi state theo lịch, có người review kết quả.

## Lỗi thường gặp và cách xử lý

| Hiện tượng | Nguyên nhân thường gặp | Cách xử lý |
|---|---|---|
| State đã bật mã hóa nhưng vẫn bị lộ | Principal có quyền đọc object và giải mã key | Thu hẹp IAM/RBAC, audit quyền và xem lại phạm vi KMS decrypt |
| Plan/apply báo AccessDenied với backend | Identity thiếu quyền đọc/ghi state hoặc thao tác lock | Cấp quyền tối thiểu theo tài liệu backend; không cấp quyền quản trị rộng |
| Không thể khôi phục version cũ | Versioning chưa bật, version đã hết hạn hoặc thiếu quyền restore | Kiểm tra versioning/retention và backup độc lập; diễn tập phục hồi định kỳ |
| State versions bị xóa quá sớm | Lifecycle expiration không phù hợp với nhu cầu phục hồi | Điều chỉnh retention, thêm backup độc lập và review policy trước khi áp dụng |
| Pipeline development đọc được state production | Role hoặc bucket policy cho phép truy cập prefix quá rộng | Tách identity, prefix, bucket hoặc account; áp dụng least privilege |
| Hai pipeline cùng ghi state | Locking không bật/không hoạt động hoặc thao tác ngoài Terraform | Bật locking, kiểm tra backend và hạn chế quyền ghi trực tiếp |
| Restore state tạo nhiều thay đổi ngoài dự kiến | Chọn sai version, workspace hoặc state không tương ứng cấu hình | Dừng apply, xác minh backend/key/workspace, lineage/serial và resource mapping |
| State backup chứa secret cũ sau khi rotate | Backup/version cũ vẫn còn trong retention | Bảo vệ bản sao, đánh giá retention và thu hồi credential cũ; không chỉ xóa state hiện tại |

## Checklist bảo vệ backend và state

- [ ] State được lưu ở backend đã được phê duyệt.
- [ ] TLS được sử dụng cho kết nối backend.
- [ ] Encryption at-rest được bật và key policy được kiểm soát.
- [ ] IAM/RBAC giới hạn quyền đọc, ghi, xóa và khôi phục theo nhu cầu.
- [ ] State production được phân tách khỏi môi trường khác.
- [ ] CI/CD dùng workload identity hoặc credential tạm thời, không dùng credential cá nhân.
- [ ] State locking được bật và hiểu đúng phạm vi bảo vệ.
- [ ] Versioning/backup đã được bật và có thể khôi phục.
- [ ] Retention giữ đủ điểm phục hồi và không xóa state versions quá sớm.
- [ ] Saved plan, backup và log được bảo vệ như state.
- [ ] Có audit log cho đọc/ghi state, thay đổi policy và thao tác key.
- [ ] Quy trình restore được diễn tập và có người phê duyệt.

## Bài tự kiểm tra

1. Mã hóa khi truyền và mã hóa khi lưu bảo vệ state trước những rủi ro nào?
2. Vì sao encryption at-rest không thay thế IAM/RBAC?
3. State locking khác gì với versioning và backup?
4. Nếu dùng S3 backend, bucket versioning giúp phục hồi state như thế nào?
5. Vì sao lifecycle expiration cần được review cùng với yêu cầu RPO/RTO?
6. Tại sao workspace không tự động là ranh giới bảo mật giữa production và development?
7. Khi phục hồi state, cần kiểm tra những thông tin nào trước khi ghi vào backend production?

Bạn hoàn thành bài khi có thể đề xuất một backend được mã hóa, phân quyền theo môi trường, có versioning/backup và retention phù hợp; đồng thời mô tả được cách phục hồi state có kiểm soát mà không làm mất tính toàn vẹn của resource mapping.

Trong module Terraform, state là một tài sản vận hành quan trọng và có thể chứa dữ liệu nhạy cảm. Hãy kết hợp encryption, least privilege, locking, versioning, backup, audit và retention thành một chính sách thống nhất; sau đó kiểm chứng chính sách bằng diễn tập phục hồi thay vì chỉ dựa vào việc backend đã được cấu hình.
