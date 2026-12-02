# Phân biệt thay đổi cấu hình với thay đổi phát hiện từ hạ tầng thực tế

Khi chạy `terraform plan`, Terraform so sánh cấu hình mong muốn với state và thông tin mới đọc được từ hạ tầng. Kết quả có thể phản ánh hai nguồn thay đổi khác nhau: người viết đã sửa HCL, hoặc hạ tầng thực tế đã bị thay đổi bên ngoài Terraform kể từ lần quản lý trước. Trường hợp thứ hai thường được gọi là drift.

Phân biệt hai nguồn này giúp người review hiểu vì sao Terraform đề xuất cập nhật, tạo lại hoặc xóa tài nguyên. Một plan có thể đồng thời chứa thay đổi do cấu hình và drift; nếu chỉ nhìn ký hiệu `~`, `+` hoặc `-`, người vận hành có thể nhầm việc Terraform thực thi ý định mới với việc Terraform sửa lại một thay đổi ngoài luồng.

## 1. Ba trạng thái Terraform dùng khi lập kế hoạch

Để hiểu plan, cần phân biệt ba khái niệm:

- **Configuration:** trạng thái mong muốn được mô tả trong các file `.tf`, biến đầu vào và module.
- **State:** ánh xạ Terraform lưu giữa địa chỉ resource và đối tượng thực tế, cùng các thuộc tính provider đã ghi nhận.
- **Remote infrastructure:** trạng thái hiện tại của tài nguyên trên nền tảng đích, được provider đọc qua API.

Terraform dùng cả ba nguồn để tính toán hành động. Cấu hình cho biết hệ thống nên ở trạng thái nào; state cho biết Terraform đang quản lý đối tượng nào và đã biết gì về chúng; refresh cập nhật quan sát từ nền tảng để plan phản ánh tình trạng hiện tại.

| So sánh | Thay đổi cấu hình | Drift từ hạ tầng thực tế |
|---|---|---|
| Nguồn phát sinh | Người sửa HCL, biến hoặc module | Người dùng, console, API hoặc hệ thống khác sửa tài nguyên ngoài Terraform |
| Cấu hình mong muốn | Đã thay đổi | Không nhất thiết thay đổi |
| Hạ tầng thực tế | Có thể vẫn giống lần trước | Khác với giá trị Terraform đã ghi nhận hoặc cấu hình mong muốn |
| Dấu hiệu trong plan | Hành động dự kiến do diff cấu hình tạo ra | Phần ghi nhận đối tượng thay đổi ngoài Terraform và hành động cần thiết để xử lý |
| Cách xử lý | Review ý định mới và tác động của nó | Xác định thay đổi có chủ đích hay không rồi quyết định cập nhật HCL hoặc khôi phục hạ tầng |

State không phải bản sao đầy đủ, luôn mới của toàn bộ nền tảng. Nó là dữ liệu quản lý mà Terraform dùng để theo dõi các đối tượng thuộc phạm vi cấu hình. Refresh giúp cập nhật những thuộc tính provider có thể đọc từ API.

## 2. Thay đổi cấu hình là gì?

Thay đổi cấu hình xảy ra khi người vận hành sửa trạng thái mong muốn trong HCL hoặc cung cấp giá trị đầu vào khác. Ví dụ, cấu hình máy chủ đang dùng `t3.micro` được đổi thành `t3.small`:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.small"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Environment = "production"
    ManagedBy   = "Terraform"
  }
}
```

Nếu hạ tầng thực tế vẫn có instance type `t3.micro`, Terraform so sánh cấu hình mới với trạng thái đã refresh và đưa ra hành động cần thiết để đạt cấu hình `t3.small`. Tùy schema provider và thuộc tính cụ thể, hành động có thể là cập nhật tại chỗ hoặc replacement.

Một số nguồn thay đổi cấu hình thường gặp:

- Sửa giá trị trực tiếp trong resource hoặc data source.
- Thay đổi input variable hoặc file `.tfvars` của môi trường.
- Thay đổi giá trị mặc định của biến hoặc thuộc tính trong object.
- Thay đổi phiên bản module, provider hoặc đầu vào được truyền từ root module.
- Thêm, bỏ hoặc đổi key trong `for_each` hoặc thay đổi số lượng `count`.

Thay đổi cấu hình có thể dẫn tới nhiều resource thay đổi do dependency graph, dù chỉ một file HCL được sửa. Vì vậy, review cần theo dõi cả resource trực tiếp và các thành phần phụ thuộc.

## 3. Drift là gì và thường phát sinh từ đâu?

Drift xảy ra khi tài nguyên thực tế thay đổi ngoài quy trình Terraform, khiến giá trị đọc từ provider không còn khớp với state đã lưu hoặc cấu hình mong muốn. Ví dụ, một kỹ sư đổi tag, mở thêm cổng firewall hoặc thay kích thước máy chủ trực tiếp trên cloud console.

Các nguồn drift thường gặp:

- Người vận hành thay đổi thuộc tính trên giao diện quản trị của cloud provider.
- Một script, pipeline khác hoặc hệ thống tự động gọi API thay đổi tài nguyên.
- Một dịch vụ bên ngoài điều chỉnh thuộc tính mà Terraform cũng quản lý.
- Một thay đổi khẩn cấp được thực hiện trực tiếp trên production rồi chưa được phản ánh lại vào HCL.
- Một tài nguyên bị xóa hoặc sửa ngoài Terraform.

Drift chỉ được phát hiện trong phạm vi Terraform có thể đọc và quản lý. Một thay đổi bên ngoài trên resource không thuộc state của cấu hình hiện tại không tự động trở thành drift của resource đó. Muốn quản lý tài nguyên hiện hữu, cần khai báo và import theo quy trình phù hợp.

## 4. Terraform refresh hạ tầng khi chạy plan

Trong một lần plan thông thường, Terraform làm mới thông tin của các resource đang được quản lý trước khi tính toán hành động. Provider truy vấn API để đọc các thuộc tính hiện tại, sau đó Terraform so sánh quan sát mới với cấu hình và state.

Lệnh cơ bản:

```bash
terraform plan
```

Nếu phát hiện tài nguyên đã thay đổi ngoài Terraform, đầu ra plan có thể có phần thông báo tương tự:

```text
Note: Objects have changed outside of Terraform

Terraform detected the following changes made outside of Terraform
since the last "terraform apply" which may have affected this plan:
  # aws_instance.app has changed
  ~ resource "aws_instance" "app" {
      ~ instance_type = "t3.micro" -> "t3.small"
    }
```

Đây là ví dụ minh họa rút gọn. Hình thức và các thuộc tính hiển thị phụ thuộc phiên bản Terraform và provider. Phần này cho biết Terraform quan sát thấy thay đổi từ bên ngoài kể từ lần apply gần nhất; phần kế tiếp của plan thể hiện hành động Terraform dự kiến để xử lý trạng thái đó theo cấu hình hiện tại.

Một lệnh `terraform plan` thông thường không triển khai các thay đổi hạ tầng. Refresh phục vụ việc lập kế hoạch; state được cập nhật bền vững khi một thao tác apply phù hợp hoàn tất. Vì vậy, không nên nhầm việc Terraform phát hiện drift trong plan với việc drift đã được tự động sửa.

## 5. Đọc một plan có cả cấu hình thay đổi và drift

Một plan có thể chứa cả hai loại thay đổi cùng lúc. Ví dụ:

1. Người vận hành sửa HCL để đổi `instance_type` từ `t3.micro` thành `t3.small`.
2. Một người khác sửa tag `Owner` trực tiếp trên console.
3. Khi plan chạy, Terraform refresh và phát hiện cả trạng thái instance type lẫn tag hiện tại.
4. Plan tính hành động cần thiết để đưa tài nguyên về cấu hình mới.

Trong trường hợp này, việc đổi instance type xuất phát từ cấu hình, còn tag bị sửa trên console là drift. Hành động cuối cùng trong plan có thể gộp cả hai khác biệt vào một update hoặc replacement tùy schema provider.

Để đọc plan chính xác, hãy tách ba câu hỏi:

- **Điều gì đã thay đổi ngoài Terraform?** Đọc phần `Objects have changed outside of Terraform`.
- **Cấu hình mới muốn trạng thái nào?** Kiểm tra diff HCL, biến và module.
- **Terraform sẽ làm gì?** Đọc phần hành động dự kiến cho từng resource và thuộc tính.

Không phải mọi dấu `~` đều là drift. Một thuộc tính có thể thay đổi vì cấu hình mới, vì drift hoặc vì cả hai. Cần so sánh nguyên nhân và giá trị trước/sau thay vì suy luận chỉ từ ký hiệu hành động.

## 6. Ví dụ: tag bị sửa ngoài console

Giả sử HCL quy định:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Environment = "production"
    Owner       = "platform-team"
  }
}
```

Một người vận hành đổi tag `Owner` trên console thành `temporary-admin`, nhưng không sửa HCL. Khi chạy `terraform plan`, Terraform đọc giá trị thực tế và nhận thấy tag khác với cấu hình mong muốn. Nếu provider quản lý tag này, plan thường đề xuất đổi lại `Owner` thành `platform-team`.

Có hai cách xử lý tùy ý định:

- Nếu thay đổi trên console là ngoài quy trình hoặc chỉ để xử lý tạm thời, xác minh lý do rồi để Terraform khôi phục giá trị trong HCL.
- Nếu thay đổi trên console là quyết định mới được phê duyệt, cập nhật HCL thành `Owner = "temporary-admin"` hoặc giá trị chuẩn mới, sau đó tạo plan để xác nhận không còn hành động ngoài ý muốn.

Không nên apply ngay chỉ vì plan có ít thay đổi. Một tag có thể được hệ thống billing, kiểm soát truy cập hoặc quy trình vận hành sử dụng; cần xác định tác động của thay đổi ngoài luồng trước khi chọn cách xử lý.

## 7. Khi tài nguyên bị thay đổi hoặc xóa ngoài Terraform

Nếu một thuộc tính cấu hình được sửa bên ngoài, Terraform có thể đề xuất cập nhật lại giá trị theo HCL. Nếu resource bị xóa trực tiếp trên nền tảng, provider có thể báo không tìm thấy đối tượng khi refresh. Terraform có thể xem resource đó không còn tồn tại trong state và đề xuất tạo lại vì cấu hình vẫn yêu cầu resource.

Ví dụ tình huống:

| Thao tác ngoài Terraform | Cách plan có thể phản ánh |
|---|---|
| Đổi thuộc tính có thể cập nhật tại chỗ | Đề xuất update để khôi phục cấu hình hoặc giữ giá trị mới nếu HCL đã cập nhật |
| Đổi thuộc tính buộc replacement | Đề xuất replacement hoặc hành động tương ứng theo schema provider |
| Xóa resource đang được quản lý | Có thể đề xuất tạo lại resource theo cấu hình |
| Xóa resource rồi đồng thời bỏ block khỏi HCL | Có thể đề xuất quên đối tượng đã mất khỏi state mà không tạo lại |
| Thay đổi một thuộc tính computed/read-only | Provider có thể cập nhật giá trị đọc được; người dùng không thể gán trực tiếp thuộc tính đó |

Không nên giả định mọi provider đều phát hiện mọi thay đổi giống nhau. Khả năng refresh phụ thuộc API, quyền đọc, schema và cách provider triển khai. Nếu provider không thể đọc một thuộc tính hoặc API không trả về nó, Terraform không thể dùng refresh để phát hiện đầy đủ thay đổi đó.

## 8. Chọn cách xử lý drift

Khi phát hiện drift, trước hết cần xác định thay đổi ngoài luồng có chủ đích, được phê duyệt và cần giữ lại hay không.

### Khôi phục hạ tầng theo HCL

Nếu drift không được phép và HCL vẫn là nguồn trạng thái mong muốn, kiểm tra plan để Terraform đưa hạ tầng về cấu hình đã khai báo. Ví dụ, tag bị sửa ngoài console sẽ được đổi lại theo HCL khi apply plan đã review.

### Chấp nhận thay đổi và cập nhật HCL

Nếu drift phản ánh quyết định mới cần duy trì, cập nhật HCL hoặc biến đầu vào để mô tả trạng thái mong muốn mới. Sau đó chạy plan để xác nhận Terraform không đề xuất hoàn tác thay đổi đó. Cách này giữ cấu hình trong version control làm nguồn chuẩn cho các lần triển khai tiếp theo.

### Chỉ cập nhật state theo trạng thái thực tế

Nếu mục tiêu là ghi nhận trạng thái hiện tại vào state mà không thay đổi hạ tầng, dùng chế độ refresh-only:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

Lệnh plan cho xem những thay đổi state sẽ được cập nhật theo thông tin đọc từ provider. Lệnh apply refresh-only ghi nhận các giá trị quan sát được vào state mà không cố đưa hạ tầng về cấu hình HCL. Sau bước này, nếu HCL vẫn mô tả giá trị cũ, một lần plan thông thường có thể tiếp tục đề xuất thay đổi hạ tầng để khớp HCL.

Vì vậy, refresh-only phù hợp khi cần đồng bộ state với thực tế, nhưng không thay thế việc quyết định và cập nhật cấu hình mong muốn. Nếu thay đổi ngoài luồng được chấp nhận lâu dài, hãy cập nhật HCL sau khi xác minh.

## 9. Phân biệt refresh-only với plan thông thường

| Lệnh | Mục đích | Có thay đổi hạ tầng không? |
|---|---|---|
| `terraform plan` | Refresh, so sánh cấu hình với trạng thái thực tế và lập kế hoạch hành động | Không, chỉ lập kế hoạch |
| `terraform apply` | Thực thi plan để đưa hạ tầng về cấu hình | Có thể có |
| `terraform plan -refresh-only` | Lập kế hoạch cập nhật state theo dữ liệu provider đọc được | Không |
| `terraform apply -refresh-only` | Ghi nhận thay đổi quan sát được vào state | Không, chỉ cập nhật state |
| `terraform plan -refresh=false` | Bỏ qua bước refresh trong lần lập kế hoạch | Không, nhưng có thể bỏ sót drift |

`-refresh=false` thường không phù hợp cho review production vì plan có thể dựa trên state cũ và không phản ánh thay đổi ngoài luồng. Chỉ dùng trong tình huống đặc biệt khi đã hiểu rõ giới hạn và có cách xác minh trạng thái khác. Không dùng nó để che drift hoặc làm plan trông ít thay đổi hơn.

Lệnh `terraform refresh` cũ đã được thay thế trong quy trình hiện đại bằng `terraform apply -refresh-only`, cho phép xem plan refresh-only trước khi ghi state. Ưu tiên quy trình có plan và review thay vì cập nhật state không qua bước xem xét.

## 10. Vai trò và giới hạn của `ignore_changes`

Lifecycle rule `ignore_changes` yêu cầu Terraform bỏ qua thay đổi của một số thuộc tính khi lập kế hoạch cập nhật sau khi resource được tạo:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Environment = "production"
  }

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

Ví dụ minh họa việc một hệ thống khác được phép cập nhật tag `LastPatchedBy`. Terraform vẫn quản lý các thuộc tính khác, trong khi thay đổi ở thuộc tính được chỉ định sẽ không tạo hành động update theo cấu hình trong các lần cập nhật tiếp theo. Cú pháp đường dẫn thuộc tính phải phù hợp với schema và phiên bản Terraform đang dùng.

`ignore_changes` không phải cách tổng quát để xử lý mọi drift. Nếu bỏ qua quá nhiều thuộc tính, Terraform có thể không còn phát hiện những thay đổi cần kiểm soát. Chỉ dùng khi có ranh giới quyền sở hữu rõ ràng giữa Terraform và hệ thống khác, ghi rõ lý do và review phạm vi thuộc tính bị bỏ qua.

`ignore_changes` cũng không đồng nghĩa với việc Terraform không refresh hoặc không lưu các giá trị thực tế. Nó điều chỉnh cách Terraform lập kế hoạch cập nhật đối với thuộc tính được chỉ định. Cần phân biệt việc đọc trạng thái, lưu state và quyết định có đề xuất thay đổi hay không.

## 11. Drift và tài nguyên chưa được Terraform quản lý

Một tài nguyên tồn tại trên cloud nhưng chưa nằm trong state của cấu hình không tự động được Terraform nhận là drift của resource khác. Terraform không quét toàn bộ tài khoản để tự nhận quyền quản lý mọi tài nguyên.

Nếu muốn quản lý tài nguyên đã tồn tại, cần khai báo resource block phù hợp và import đối tượng vào state theo quy trình được hỗ trợ:

```bash
terraform import aws_s3_bucket.assets example-existing-bucket
```

Lệnh import gắn đối tượng hiện hữu với địa chỉ resource trong state. Sau đó cần hoàn thiện HCL để mô tả đúng trạng thái mong muốn và chạy plan để phát hiện khác biệt còn lại. Import không tự sinh toàn bộ cấu hình chính xác cho mọi resource và không thay thế review.

Không import một tài nguyên đang được quản lý bởi state khác nếu chưa có kế hoạch chuyển quyền sở hữu. Hai cấu hình cùng quản lý một đối tượng có thể gây xung đột, thao tác ghi đè và khó xác định nguồn chuẩn.

## 12. Đánh giá drift trong môi trường nhóm và CI/CD

Trong môi trường nhiều người, drift thường xuất hiện khi có thao tác khẩn cấp hoặc một hệ thống khác cùng điều chỉnh tài nguyên. Quy trình nên ghi nhận ai thực hiện, lý do, thời điểm và phạm vi thay đổi; sau đó đưa kết quả vào HCL hoặc khôi phục theo quyết định được phê duyệt.

Một quy trình review có thể gồm:

1. Chạy plan trong đúng workspace, backend và tài khoản môi trường.
2. Đọc phần thông báo thay đổi ngoài Terraform.
3. So sánh với diff HCL và biến đầu vào của pull request.
4. Xác định drift có được phê duyệt hay là thay đổi ngoài quy trình.
5. Chọn khôi phục, cập nhật HCL hoặc refresh-only theo mục tiêu.
6. Tạo plan mới nếu cấu hình hoặc state đã thay đổi và review lại toàn bộ hành động.
7. Apply plan đã được phê duyệt bằng danh tính có quyền tối thiểu cần thiết.

Nên hạn chế thay đổi thủ công trực tiếp trên production, nhưng vẫn có thể cần quy trình break-glass cho sự cố. Sau thao tác khẩn cấp, cần ghi lại thay đổi và đồng bộ HCL/state có kiểm soát để lần triển khai sau không vô tình hoàn tác một quyết định vận hành cần giữ.

Plan file và state có thể chứa thông tin nhạy cảm. Khi lưu làm artifact CI/CD, cần giới hạn quyền đọc, thời gian lưu và tránh in nội dung nhạy cảm vào log công khai.

## 13. Các dấu hiệu cần chú ý khi review

| Dấu hiệu trong plan | Câu hỏi review |
|---|---|
| Có phần `Objects have changed outside of Terraform` | Ai hoặc hệ thống nào đã thay đổi tài nguyên? Có ticket hoặc phê duyệt không? |
| Resource có diff dù HCL không đổi | Có drift, thay đổi provider, giá trị computed hoặc refresh khác biệt không? |
| Plan muốn khôi phục tag, rule hoặc cấu hình mạng | Thay đổi ngoài luồng có chủ đích hay vi phạm quy ước? |
| Resource bị đề xuất tạo lại sau khi bị xóa ngoài console | Có cần khôi phục resource hay quyết định ngừng quản lý nó? |
| Nhiều data source hoặc thuộc tính thành unknown | Có dependency thay đổi khiến việc đọc bị trì hoãn không? |
| Plan không hiển thị thay đổi mà nhóm biết đã xảy ra | Có dùng `-refresh=false`, `ignore_changes` hoặc provider không đọc được thuộc tính đó không? |

Nếu plan khác với kỳ vọng, không nên apply để “xem điều gì xảy ra”. Hãy kiểm tra workspace, backend, credentials, provider version, state và phần refresh trước khi quyết định.

## 14. Quy trình xử lý một plan có drift

Ví dụ, HCL quản lý security group với cổng HTTPS duy nhất:

```hcl
resource "aws_security_group" "web" {
  name        = "web-access"
  description = "HTTPS access for web service"
  vpc_id      = var.vpc_id

  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

Một người vận hành thêm rule SSH từ console để xử lý sự cố. Khi plan chạy, Terraform refresh và phát hiện rule ngoài cấu hình. Người review cần xác định:

1. Rule SSH có được phê duyệt và còn cần thiết không?
2. Source CIDR có giới hạn đúng phạm vi và có thời hạn không?
3. Nếu không được phép, có thể để Terraform loại bỏ rule trong plan sau khi xác nhận không còn người dùng phụ thuộc không?
4. Nếu cần giữ, có nên thêm rule vào HCL, kèm validation và review bảo mật không?
5. Có hệ thống khác chịu trách nhiệm quản lý rule đó không; nếu có, ranh giới quyền sở hữu và `ignore_changes` đã được thiết kế rõ chưa?

Sau khi quyết định, cập nhật HCL hoặc xác nhận plan khôi phục, chạy plan mới và review toàn bộ thay đổi. Chỉ apply khi người chịu trách nhiệm hiểu tác động tới kết nối hiện tại và có phương án xử lý nếu truy cập bị gián đoạn.

## 15. Thực hành tốt khi phân biệt cấu hình và drift

Hãy xem plan như bằng chứng về ba trạng thái: cấu hình, state và hạ tầng thực tế. Tách rõ ý định mới trong HCL khỏi thay đổi ngoài luồng được phát hiện khi refresh. Khi drift xuất hiện, xác minh nguồn gốc và quyết định giữ hay khôi phục trước khi apply. Nếu chấp nhận thay đổi lâu dài, cập nhật HCL để cấu hình phản ánh quyết định đó; nếu chỉ cần đồng bộ quan sát vào state, dùng refresh-only sau khi review.

Không bỏ qua refresh để che khác biệt, không dùng `ignore_changes` tràn lan và không để nhiều state cùng quản lý một tài nguyên. Kết hợp version control, quyền apply có kiểm soát, plan được review và quy trình ghi nhận thay đổi khẩn cấp giúp nhóm phân biệt được thay đổi mong muốn với drift, giảm nguy cơ hoàn tác nhầm và giữ hạ tầng nhất quán qua các lần triển khai.
