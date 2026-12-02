# Tạo sai lệch có kiểm soát rồi lựa chọn cách xử lý

Configuration drift là khác biệt giữa trạng thái thực tế của hạ tầng và trạng thái được mô tả trong Infrastructure as Code (IaC). Drift có thể xuất hiện do thao tác thủ công, một công cụ khác, thay đổi tự động của nền tảng hoặc một lần triển khai chỉ hoàn tất một phần. Không phải mọi drift đều phải xử lý theo cùng một cách: có thay đổi cần khôi phục ngay, có thay đổi hợp lệ cần được đưa vào mã nguồn, và có trường hợp phải giữ tạm thời theo ngoại lệ có kiểm soát.

Cách học tốt là tạo một sai lệch nhỏ trong môi trường sandbox, quan sát công cụ phát hiện nó, rồi quyết định cách xử lý dựa trên nguồn thay đổi, mục tiêu vận hành và quyền sở hữu. Bài thực hành này dùng một S3 bucket được Terraform quản lý. Ta thay đổi một tag trực tiếp bằng AWS CLI, sau đó so sánh ba hướng: khôi phục cấu hình, chấp nhận thay đổi và cập nhật IaC, hoặc giữ ngoại lệ có thời hạn.

## 1. Mục tiêu và nguyên tắc an toàn

Hoàn thành bài thực hành, người học có thể:

- Phân biệt cấu hình mong muốn, state đã lưu và trạng thái thực tế.
- Tạo một drift có phạm vi nhỏ và có thể hoàn tác.
- Phát hiện drift bằng `terraform plan` và `terraform plan -refresh-only`.
- Đọc plan để hiểu thuộc tính nào đã thay đổi và hành động nào được đề xuất.
- Chọn khôi phục, chấp nhận, ngoại lệ hoặc chuyển quyền quản lý.
- Xác minh trạng thái sau xử lý và lưu bằng chứng.

Chỉ thực hiện trong account/project sandbox với tài nguyên dành riêng cho bài học. Không tạo drift trên production, không sửa IAM, network route, firewall, database hoặc tài nguyên chứa dữ liệu thật trong bài thực hành cơ bản. Trước khi thay đổi, xác nhận bucket không chứa dữ liệu quan trọng, ghi lại giá trị ban đầu và bảo đảm có quyền khôi phục.

## 2. Ba trạng thái cần đối chiếu

Một lần kiểm tra drift liên quan đến ba nguồn thông tin:

1. **Cấu hình mong muốn:** mã Terraform mô tả trạng thái mà nhóm muốn duy trì.
2. **State:** bản ghi Terraform lưu về tài nguyên và thuộc tính đã biết ở lần cập nhật gần nhất.
3. **Trạng thái thực tế:** thuộc tính hiện tại được provider đọc từ API của cloud.

Ví dụ ban đầu:

| Nguồn | `purpose` tag |
|---|---|
| Terraform configuration | `artifact-storage` |
| Terraform state | `artifact-storage` |
| S3 bucket thực tế | `artifact-storage` |

Khi cả ba nguồn khớp nhau, Terraform thường không đề xuất thay đổi cho thuộc tính này. Nếu người vận hành sửa tag trực tiếp trên AWS thành `artifact-debug`, cấu hình và state chưa đổi nhưng trạng thái thực tế đã khác.

| Nguồn | `purpose` tag sau khi tạo drift |
|---|---|
| Terraform configuration | `artifact-storage` |
| Terraform state trước refresh | `artifact-storage` |
| S3 bucket thực tế | `artifact-debug` |

Terraform cần đọc lại hệ thống đích để phát hiện sự khác biệt. State không tự cập nhật ngay khi một người sửa tài nguyên trên console hoặc gọi API ngoài Terraform.

## 3. Chuẩn bị tài nguyên sandbox bằng Terraform

Tạo một thư mục thực hành riêng, cấu hình provider AWS và một bucket dành riêng cho bài học. Ví dụ:

```hcl
variable "bucket_name" {
  description = "Tên duy nhất của bucket thực hành"
  type        = string
  nullable    = false
}

provider "aws" {
  region = "us-east-1"
}

resource "aws_s3_bucket" "drift_lab" {
  bucket = var.bucket_name

  tags = {
    owner       = "team-platform"
    environment = "sandbox"
    purpose     = "artifact-storage"
  }
}
```

Tên bucket phải duy nhất trên phạm vi toàn cầu. Cấp giá trị `bucket_name` qua tệp biến cục bộ không commit hoặc cơ chế đầu vào của môi trường sandbox. Cấu hình thực tế cần khóa phiên bản provider và sử dụng backend state được tổ chức phê duyệt nếu làm việc theo nhóm.

Khởi tạo và kiểm tra:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Đọc plan và xác nhận nó chỉ tạo bucket dự kiến trong account và region sandbox. Sau khi xác nhận, apply:

```bash
terraform apply
```

Kiểm tra bucket và lưu giá trị tag ban đầu:

```bash
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

Ở bước này, `purpose` phải là `artifact-storage`. Nếu bucket đã tồn tại hoặc được một state khác quản lý, dừng bài thực hành và xác minh quyền sở hữu; không import hoặc ghi đè chỉ để tiếp tục ví dụ.

## 4. Tạo drift có kiểm soát ngoài Terraform

Ta sẽ thay đổi riêng tag `purpose` trực tiếp qua AWS CLI. Thao tác `put-bucket-tagging` thay thế toàn bộ TagSet của bucket, vì vậy phải gửi lại đầy đủ các tag đang cần giữ. Không gửi riêng tag mới nếu không muốn vô tình xóa các tag còn lại.

Tạo tệp `tags-drift.json` trong thư mục thực hành:

```json
{
  "TagSet": [
    { "Key": "owner", "Value": "team-platform" },
    { "Key": "environment", "Value": "sandbox" },
    { "Key": "purpose", "Value": "artifact-debug" }
  ]
}
```

Áp dụng thay đổi ngoài Terraform:

```bash
aws s3api put-bucket-tagging \
  --bucket "$BUCKET_NAME" \
  --tagging file://tags-drift.json
```

Đọc lại để xác nhận API đã nhận thay đổi:

```bash
aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
```

Giờ đây `purpose` trên bucket là `artifact-debug`, trong khi cấu hình Terraform vẫn là `artifact-storage`. Đây là drift có chủ đích để học cách phát hiện và xử lý. Ghi lại thời điểm, actor, giá trị trước/sau và lý do tạo drift để không nhầm nó với thay đổi trái phép.

## 5. Phát hiện drift bằng Terraform plan

Chạy plan bình thường:

```bash
terraform plan
```

Mặc định, Terraform refresh các resource được quản lý trước khi so sánh trạng thái thực tế với cấu hình. Nếu provider đọc được tag và bucket nằm trong state hiện tại, plan sẽ nhận ra `purpose` đang khác. Terraform có thể đề xuất cập nhật tag từ `artifact-debug` trở lại `artifact-storage`.

Plan là đề xuất, chưa thay đổi bucket. Hãy đọc kỹ:

- Resource nào bị ảnh hưởng?
- Thuộc tính nào thay đổi?
- Thao tác là update tại chỗ, replacement hay destroy/create?
- Có thuộc tính nào khác ngoài phạm vi bài học bị thay đổi không?
- Plan có chứa resource ngoài bucket sandbox không?

Nếu plan đề xuất thay thế hoặc xóa tài nguyên ngoài dự kiến, không apply. Xác minh provider, state, workspace, biến đầu vào và phạm vi plan trước khi tiếp tục.

Để phân biệt plan không có thay đổi, có thay đổi và lỗi khi tự động hóa, có thể dùng:

```bash
terraform plan -detailed-exitcode
```

Thông thường mã thoát `0` biểu thị không có thay đổi, `1` biểu thị lỗi và `2` biểu thị có thay đổi được đề xuất. Trong bài thực hành, drift sẽ làm xuất hiện plan có thay đổi nên mã thoát thường là `2`.

## 6. Xem riêng thay đổi state bằng refresh-only

Nếu muốn quan sát Terraform sẽ cập nhật state như thế nào khi đọc được trạng thái thực tế, chạy:

```bash
terraform plan -refresh-only
```

Refresh-only plan trình bày các thay đổi state cần thiết để phản ánh dữ liệu đọc từ provider. Nó không đề xuất sửa bucket để khớp cấu hình trong lần plan đó.

Nếu đã xác minh thay đổi ngoài Terraform là hợp lệ và muốn ghi nhận trạng thái thực tế vào state, có thể áp dụng kế hoạch refresh-only:

```bash
terraform apply -refresh-only
```

Lệnh này cập nhật state theo trạng thái thực tế; nó không thay đổi tag trên S3 bucket. Sau khi chạy, state có thể ghi nhận `purpose = artifact-debug`, trong khi mã Terraform vẫn khai báo `artifact-storage`.

Đây là điểm quan trọng: **refresh-only không tự chấp nhận thay đổi làm trạng thái mong muốn**. Nếu cấu hình vẫn giữ giá trị cũ, một lần `terraform plan` bình thường tiếp theo vẫn đề xuất đưa tài nguyên về `artifact-storage`.

Chỉ chạy `apply -refresh-only` sau khi đã review và quyết định rõ rằng việc ghi nhận trạng thái thực tế vào state là phù hợp. Với bài thực hành, có thể xem plan refresh-only trước và hủy để giữ state cũ, sau đó thử từng phương án trên một lượt riêng.

## 7. Phân loại drift trước khi chọn cách xử lý

Phát hiện drift chỉ cho biết có khác biệt. Nó chưa cho biết thay đổi đó có đúng, sai, khẩn cấp hay được phê duyệt. Trước khi sửa, xác định:

1. Ai hoặc hệ thống nào tạo thay đổi?
2. Thay đổi có yêu cầu, ticket hoặc phê duyệt liên quan không?
3. Nó có ảnh hưởng đến bảo mật, dữ liệu, availability, chi phí hoặc tuân thủ không?
4. Có dịch vụ hoặc nhóm khác đang phụ thuộc vào giá trị mới không?
5. Tài nguyên và thuộc tính này thuộc quyền quản lý của Terraform hay một hệ thống khác?
6. Có cần giữ thay đổi lâu dài, hoàn tác ngay hay chấp nhận tạm thời?

Đối chiếu audit log của cloud, pipeline run, commit và thông tin owner để xác định nguồn thay đổi. Không mặc định mọi khác biệt đều là lỗi; cũng không mặc định một thay đổi thủ công là hợp lệ chỉ vì dịch vụ vẫn hoạt động.

## 8. Phương án A: Khôi phục cấu hình được khai báo

Chọn phương án này khi drift không được phê duyệt, không có lý do vận hành để duy trì hoặc làm giảm mức bảo mật và độ tin cậy.

Với ví dụ hiện tại, Terraform khai báo `purpose = artifact-storage` và thay đổi trực tiếp thành `artifact-debug` chỉ được tạo để thực hành. Ta muốn khôi phục giá trị ban đầu.

Quy trình:

1. Xác nhận Terraform configuration vẫn là nguồn mong muốn và giá trị `artifact-storage` là đúng.
2. Chạy `terraform plan` để xem Terraform đề xuất khôi phục tag.
3. Xác nhận plan chỉ sửa bucket sandbox và không có thao tác thay thế hoặc xóa ngoài dự kiến.
4. Lưu plan đã review nếu quy trình yêu cầu.
5. Apply đúng plan sau khi được phê duyệt.
6. Đọc lại tag qua AWS CLI và chạy plan lần nữa.

Ví dụ:

```bash
terraform plan -out=restore-drift.tfplan
terraform show restore-drift.tfplan
terraform apply restore-drift.tfplan

aws s3api get-bucket-tagging --bucket "$BUCKET_NAME"
terraform plan
```

Kết quả mong đợi: tag `purpose` trở lại `artifact-storage`; plan cuối không còn đề xuất sửa tag. Nếu state hoặc tài nguyên thay đổi trong lúc chờ phê duyệt, saved plan có thể không còn hợp lệ. Tạo plan mới và review lại thay vì cố áp dụng plan cũ.

Plan artifact có thể chứa dữ liệu nhạy cảm của các resource khác trong cùng state. Lưu nó ở nơi riêng tư, giới hạn quyền truy cập và thời hạn lưu.

## 9. Phương án B: Chấp nhận thay đổi và cập nhật IaC

Chọn phương án này khi thay đổi ngoài Terraform đã được đánh giá, có lý do hợp lệ và cần trở thành trạng thái mong muốn lâu dài.

Ví dụ, nhóm quyết định bucket này thực sự phục vụ artifact debug lâu dài và `purpose = artifact-debug` là giá trị phân loại mới được phê duyệt.

Quy trình:

1. Xác minh owner và lý do thay đổi.
2. Cập nhật Terraform configuration để `purpose` thành `artifact-debug`.
3. Review mã và tạo plan trên đúng workspace/backend.
4. Nếu state cần ghi nhận thay đổi đã xảy ra ngoài Terraform, xem xét `terraform plan -refresh-only`; chỉ apply refresh-only sau khi được duyệt.
5. Chạy `terraform plan` bình thường để xác nhận mã và trạng thái thực tế hội tụ.
6. Apply nếu plan còn đề xuất thay đổi cần thiết.
7. Đọc lại tag và lưu bằng chứng.

Trong tình huống này, nếu bucket thực tế đã có `artifact-debug` và mã cũng được cập nhật thành giá trị đó, plan bình thường sau refresh có thể không cần sửa tài nguyên. State vẫn cần được cập nhật và kiểm tra theo quy trình của backend.

Không chỉ sửa state để làm mất cảnh báo. Nếu thay đổi phải tồn tại, mã IaC cần phản ánh quyết định mới; nếu không, lần plan sau có thể đưa tài nguyên trở lại giá trị cũ.

## 10. Phương án C: Giữ ngoại lệ có kiểm soát

Đôi khi thay đổi là hợp lệ trong thời gian ngắn nhưng chưa thể cập nhật cấu hình chính ngay. Ví dụ, đội vận hành cần một tag tạm để hỗ trợ điều tra hoặc một thay đổi khẩn cấp đang chờ cửa sổ bảo trì.

Một ngoại lệ cần ghi rõ:

- Resource và thuộc tính được phép khác cấu hình.
- Giá trị hiện tại và giá trị chuẩn.
- Lý do nghiệp vụ hoặc kỹ thuật.
- Người yêu cầu và người phê duyệt.
- Owner chịu trách nhiệm theo dõi.
- Rủi ro còn lại và biện pháp giảm thiểu.
- Thời điểm bắt đầu, thời hạn và điều kiện kết thúc.
- Ticket hoặc bằng chứng liên quan.

Nếu một hệ thống khác được giao quyền quản lý một thuộc tính, phải xác định ranh giới ownership rõ. Tránh dùng `lifecycle.ignore_changes` rộng cho toàn bộ `tags` chỉ để làm plan hết cảnh báo. Cơ chế bỏ qua có thể che những thay đổi tag không được phép và làm giảm khả năng phát hiện drift.

Nếu sử dụng `ignore_changes` cho một thuộc tính được ủy quyền quản lý, phạm vi phải hẹp, có tài liệu, owner và kiểm tra độc lập. Ngoại lệ hết hạn cần được rà soát, thu hồi hoặc chuyển thành cấu hình IaC chính thức.

Với bài thực hành, không cần bật `ignore_changes`. Hãy ghi nhận ngoại lệ trong một bản ghi hoặc ticket mô phỏng, sau đó chọn một thời điểm kết thúc và khôi phục hoặc cập nhật cấu hình.

## 11. Khi tài nguyên không có trong state

Một trường hợp khác là tài nguyên được tạo ngoài Terraform và chưa được quản lý bởi state hiện tại. Đây không đơn thuần là drift của một thuộc tính; đó có thể là tài nguyên chưa được quản lý.

Trước tiên cần xác định:

- Tài nguyên có thuộc đúng account/project và môi trường không?
- Có owner và mục đích hợp lệ không?
- Có state khác hoặc công cụ khác đang quản lý không?
- Có nên tiếp tục giữ tài nguyên hay xóa theo quy trình?

Nếu cần quản lý lâu dài bằng Terraform, có thể viết cấu hình tương ứng rồi dùng quy trình import phù hợp để đưa resource vào state. Sau import, phải chạy plan và điều chỉnh mã để Terraform không đề xuất thay đổi ngoài dự kiến. Nếu tài nguyên không hợp lệ, owner cần đánh giá phụ thuộc và phê duyệt xóa bằng công cụ có thẩm quyền.

Không import một resource chỉ để làm inventory biến mất và không xóa resource chỉ vì nó chưa có trong state hiện tại. Có thể nó thuộc một hệ thống hoặc nhóm khác.

## 12. Quyết định theo loại drift

| Tình huống | Hướng xử lý thường phù hợp | Điều cần xác minh |
|---|---|---|
| Thay đổi trái phép hoặc không còn cần thiết | Khôi phục theo IaC | Tác động, owner, plan và thời điểm an toàn |
| Thay đổi hợp lệ cần duy trì | Cập nhật IaC và review | Yêu cầu mới, module caller, policy và tài liệu |
| Thay đổi tạm thời được phê duyệt | Ngoại lệ có thời hạn | Phạm vi, owner, giảm thiểu và expiry |
| Resource mới chưa được quản lý | Import hoặc xóa sau đánh giá | Ownership, dependency và nguồn state hiện tại |
| Thuộc tính do hệ thống khác quản lý | Phân định ownership | Cách tránh hai hệ thống cùng ghi và cách giám sát |
| Khác biệt do provider/API hoặc thuộc tính computed | Điều tra schema và hành vi | Phiên bản provider, API và dữ liệu đọc được |

Không có một lựa chọn mặc định cho mọi trường hợp. Quyết định cần dựa trên mục tiêu đã phê duyệt, tác động và nguồn quản lý có thẩm quyền.

## 13. Xác minh sau khi xử lý

Sau khi khôi phục hoặc chấp nhận drift, cần kiểm tra cả tài nguyên thực tế và trạng thái quản lý:

1. Đọc lại thuộc tính qua API hoặc console.
2. Chạy `terraform plan` để kiểm tra cấu hình, state và thực tế đã hội tụ.
3. Xác nhận plan không còn thay đổi ngoài dự kiến.
4. Kiểm tra log/audit event và ghi nhận thao tác xử lý.
5. Cập nhật ticket, owner và trạng thái ngoại lệ nếu có.
6. Xác minh các ứng dụng hoặc thành phần phụ thuộc không bị ảnh hưởng.

Plan không có thay đổi chỉ chứng minh không có khác biệt được Terraform phát hiện trong phạm vi cấu hình, state, provider và quyền hiện có. Nó không chứng minh mọi resource trong cloud đều đúng hoặc toàn bộ dịch vụ hoạt động khỏe mạnh.

## 14. Bằng chứng cần lưu

Một bản ghi xử lý drift nên có:

- Thời điểm phát hiện và pipeline/run ID.
- Repository, commit SHA, Terraform/provider version.
- Workspace, backend/state reference và môi trường.
- Resource address và thuộc tính bị lệch.
- Giá trị trong cấu hình, state và thực tế nếu có thể xác định an toàn.
- Nguồn tạo thay đổi: actor, API, console hoặc hệ thống khác.
- Quyết định: restore, adopt, exception, import hoặc delete.
- Người review/phê duyệt và lý do.
- Plan artifact ID/checksum nếu có.
- Kết quả apply/refresh-only và xác minh sau xử lý.
- Thời hạn và owner của ngoại lệ.

Không lưu credential hoặc secret vào ticket, log hay manifest. State và saved plan cần được bảo vệ theo chính sách dữ liệu nhạy cảm của tổ chức.

## 15. Lỗi thường gặp khi xử lý drift

- **Apply ngay khi thấy plan:** có thể ghi đè thay đổi khẩn cấp hoặc hợp lệ.
- **Chỉ chạy refresh-only rồi cho rằng đã sửa xong:** state được cập nhật nhưng cấu hình mong muốn có thể vẫn khác thực tế.
- **Sửa state mà không sửa mã:** drift sẽ xuất hiện lại trong plan bình thường.
- **Sửa mã mà không review tác động:** có thể vô tình chấp nhận thay đổi không an toàn.
- **Dùng ignore_changes rộng:** che cả thay đổi không mong muốn và làm giảm khả năng kiểm soát.
- **Chạy plan trên nhầm workspace hoặc backend:** kết quả không đại diện cho môi trường cần xử lý.
- **Bỏ qua state lock hoặc saved plan stale:** có thể xung đột với một lần triển khai khác.
- **Không xác minh sau apply:** không biết tài nguyên thực tế đã đạt trạng thái mong muốn chưa.
- **Không ghi nhận owner và nguồn thay đổi:** drift có thể tái diễn mà không ai chịu trách nhiệm.

## 16. Bài tập thực hành

Thực hiện trong sandbox với một bucket riêng:

1. Tạo bucket bằng Terraform với tags `owner=team-platform`, `environment=sandbox`, `purpose=artifact-storage`.
2. Xác minh giá trị tag ban đầu bằng AWS CLI.
3. Dùng `put-bucket-tagging` để đổi `purpose` thành `artifact-debug`, gửi lại đầy đủ các tag.
4. Chạy `terraform plan` và ghi lại thay đổi được đề xuất.
5. Chạy `terraform plan -refresh-only` và mô tả state sẽ thay đổi ra sao.
6. Chọn phương án restore: giữ mã cũ, apply plan sau review, đọc lại tag và xác nhận plan sạch.
7. Tạo lại drift trên sandbox và chọn phương án adopt: cập nhật mã thành giá trị mới, review, đồng bộ state khi cần và xác nhận plan sạch.
8. Viết một bản ghi ngoại lệ mô phỏng với owner, lý do, phạm vi và thời hạn; giải thích vì sao không nên bỏ qua toàn bộ tag.
9. Thu thập bằng chứng và xác nhận không có tài nguyên ngoài phạm vi bị thay đổi.
10. Dọn dẹp bucket theo quy trình sandbox sau khi xác minh không còn dữ liệu cần giữ.

Không cần thực hiện cả ba phương án trên cùng một lần drift. Tạo lại trạng thái ban đầu giữa các lượt thử để mỗi quyết định có thể được quan sát độc lập.

## 17. Những điểm cần ghi nhớ

- Drift là khác biệt giữa cấu hình mong muốn và trạng thái thực tế; state có thể chưa biết thay đổi ngoài Terraform.
- Tạo drift chỉ trong sandbox, với tài nguyên nhỏ, có thể hoàn tác và có giá trị ban đầu được ghi lại.
- `terraform plan` refresh và đề xuất hành động để hội tụ về cấu hình.
- `terraform plan -refresh-only` cho biết state sẽ được cập nhật thế nào theo thực tế; `terraform apply -refresh-only` chỉ cập nhật state, không sửa tài nguyên.
- Khôi phục khi thay đổi không được chấp nhận; cập nhật IaC khi thay đổi hợp lệ cần duy trì; dùng ngoại lệ có thời hạn khi chỉ được phép tạm thời.
- `ignore_changes` không giải quyết drift; nó có thể che một phần khác biệt khỏi plan.
- Resource ngoài state cần được xác minh ownership trước khi import hoặc xóa.
- Review plan, kiểm tra state lock và xác minh target trước khi apply.
- Sau xử lý, đọc lại API và chạy plan để xác nhận hội tụ.
- Lưu actor, lý do, quyết định, phê duyệt và bằng chứng để ngăn drift tái diễn.

Thực hành tạo drift có kiểm soát giúp người vận hành hiểu rằng phát hiện khác biệt mới chỉ là bước đầu. Quyết định đúng phụ thuộc vào việc xác định ai tạo thay đổi, trạng thái nào đã được phê duyệt và ai có quyền sở hữu tài nguyên. Khi biết lúc nào cần khôi phục, lúc nào cần cập nhật mã và lúc nào phải quản lý ngoại lệ, nhóm có thể duy trì IaC nhất quán mà vẫn xử lý được nhu cầu vận hành thực tế.
