# Phát hiện sai lệch bằng việc đọc lại hệ thống đích

Infrastructure as Code (IaC) mô tả trạng thái hạ tầng mà nhóm mong muốn duy trì. Tuy nhiên, tài nguyên thực tế có thể thay đổi sau khi triển khai: kỹ sư chỉnh sửa trực tiếp trên cloud, công cụ khác thực hiện thay đổi, dịch vụ tự cập nhật thuộc tính hoặc một lần triển khai chỉ hoàn tất một phần. Khi trạng thái thực tế khác với cấu hình và trạng thái quản lý đã thống nhất, hệ thống xuất hiện **configuration drift**.

Một cách phát hiện drift là yêu cầu công cụ IaC đọc lại tài nguyên từ hệ thống đích qua API của provider. Công cụ lấy các thuộc tính hiện tại, đối chiếu với state đã lưu và cấu hình mong muốn, rồi trình bày những điểm khác biệt. Với Terraform, refresh và các lệnh plan liên quan hỗ trợ quá trình này.

Đọc lại hệ thống đích là bước quan trọng vì state có thể đã cũ. Tuy nhiên, một lần đọc thành công chỉ phản ánh những tài nguyên, thuộc tính và quyền mà công cụ có thể quan sát tại thời điểm đó. Cần hiểu dữ liệu nào được đọc, khác biệt nào được phát hiện và khi nào nên cập nhật state hoặc khôi phục cấu hình.

## 1. Configuration drift là gì?

Configuration drift là sự khác biệt giữa trạng thái thực tế của tài nguyên và trạng thái được mô tả hoặc quản lý trong IaC. Drift có thể xuất hiện theo nhiều cách:

- **Thay đổi thủ công:** người vận hành mở thêm cổng firewall, đổi kích thước máy hoặc sửa chính sách lưu trữ trực tiếp trên giao diện cloud.
- **Thay đổi từ công cụ khác:** pipeline khác, công cụ quản lý cấu hình hoặc hệ thống tự động hóa cập nhật tài nguyên ngoài phạm vi IaC hiện tại.
- **Thay đổi do dịch vụ:** nền tảng tự điều chỉnh thuộc tính, cập nhật giá trị mặc định hoặc thay đổi trạng thái vận hành.
- **Thay đổi không hoàn tất:** một lần triển khai bị gián đoạn sau khi API đã thay đổi tài nguyên nhưng state chưa được cập nhật đầy đủ.
- **Thay đổi mã chưa áp dụng:** cấu hình đã thay đổi nhưng hạ tầng vẫn ở trạng thái cũ.

Ví dụ, Terraform khai báo security group chỉ cho phép HTTPS từ một dải mạng nội bộ. Sau đó, một kỹ sư thêm rule SSH từ một dải IP rộng trực tiếp trên cloud. Nếu rule mới không được mô tả trong IaC, trạng thái thực tế đã lệch khỏi trạng thái mong muốn.

Không phải mọi khác biệt đều là drift cần sửa. Một số thuộc tính được nền tảng tự tính, thay đổi theo thời gian hoặc được chủ ý quản lý bởi hệ thống khác. Nhóm cần xác định thuộc tính nào do IaC sở hữu, thuộc tính nào được phép thay đổi và ngoại lệ nào đã được phê duyệt.

## 2. Ba trạng thái cần phân biệt

Để hiểu kết quả đọc lại, cần phân biệt ba nguồn thông tin:

1. **Cấu hình mong muốn:** mã IaC và dữ liệu đầu vào mô tả trạng thái nhóm muốn duy trì.
2. **State đã lưu:** bản ghi liên kết địa chỉ resource với tài nguyên thực tế và các thuộc tính được biết ở lần cập nhật gần nhất.
3. **Trạng thái hệ thống đích:** thuộc tính hiện tại được đọc từ API của nền tảng hoặc dịch vụ.

State không phải bản sao luôn mới của hệ thống đích. Nếu một người thay đổi tài nguyên ngoài Terraform, state có thể vẫn giữ giá trị cũ. Quá trình refresh đọc lại tài nguyên và cập nhật thông tin quan sát được trong bộ nhớ làm việc của lần chạy.

```mermaid
flowchart TD
    A[Cấu hình mong muốn] --> D[Terraform Core]
    B[State đã lưu] --> D
    C[API hệ thống đích] -->|Provider đọc tài nguyên| D
    D --> E[Đối chiếu các thuộc tính]
    E --> F[Plan và báo cáo khác biệt]
    F --> G{Quyết định xử lý}
    G --> H[Cập nhật state theo thực tế]
    G --> I[Đưa hạ tầng về cấu hình mong muốn]
    G --> J[Chấp nhận ngoại lệ có kiểm soát]
```

Kết quả đối chiếu giúp trả lời hai câu hỏi khác nhau: tài nguyên thực tế có khác state hay không, và tài nguyên thực tế có khác cấu hình mong muốn hay không. Hai câu hỏi này liên quan nhưng không giống nhau.

## 3. Công cụ đọc lại hệ thống đích như thế nào?

Trong Terraform, provider là thành phần giao tiếp với API của nền tảng. Khi refresh, Terraform yêu cầu provider đọc thông tin của các resource đang được quản lý. Provider gọi API tương ứng, diễn giải phản hồi và trả các thuộc tính mà nó hỗ trợ về cho Terraform.

Luồng khái quát:

1. Terraform xác định các resource có trong state và cấu hình.
2. Terraform khởi tạo provider với cấu hình và danh tính xác thực phù hợp.
3. Provider gọi API đọc tài nguyên trên hệ thống đích.
4. Nền tảng trả về ID, thuộc tính và trạng thái hiện tại.
5. Provider chuyển dữ liệu theo schema của resource.
6. Terraform so sánh dữ liệu đọc được với state và cấu hình mong muốn.
7. Terraform trình bày khác biệt trong plan hoặc kết quả refresh-only.

Ví dụ, nếu cấu hình khai báo `instance_type = "t3.small"` nhưng người vận hành đổi máy trên cloud thành `t3.medium`, provider có thể đọc loại máy hiện tại. Terraform sau đó so sánh giá trị đọc được với cấu hình và có thể đề xuất thay đổi để đưa máy về loại đã khai báo, tùy thuộc thuộc tính và quy tắc của provider.

Quá trình này cần credential có quyền đọc các tài nguyên liên quan. Quyền đọc có thể khác quyền tạo, cập nhật hoặc xóa. Một danh tính chỉ có quyền đọc phù hợp có thể dùng cho các đợt kiểm tra drift định kỳ, giảm nguy cơ việc phát hiện vô tình làm thay đổi hạ tầng.

## 4. Phát hiện drift bằng `terraform plan`

Theo mặc định, `terraform plan` refresh các resource được quản lý trước khi so sánh cấu hình mong muốn với trạng thái hiện tại. Vì vậy, plan thường là cách trực tiếp để phát hiện thay đổi ngoài Terraform và xem công cụ đề xuất gì để hội tụ về cấu hình.

```bash
terraform plan
```

Nếu hệ thống đích khác cấu hình, plan có thể hiển thị các thao tác:

- Cập nhật tại chỗ (update in-place).
- Thay thế tài nguyên (destroy and create hoặc create and destroy, tùy thuộc quy tắc resource và lifecycle).
- Tạo tài nguyên mới nếu cấu hình yêu cầu nhưng chưa có đối tượng tương ứng.
- Xóa tài nguyên đang được quản lý nếu nó không còn trong cấu hình.

Plan chỉ trình bày đề xuất. Chạy `terraform plan` không tự apply các thay đổi được đề xuất. Đây là điểm hữu ích cho quy trình phát hiện drift: nhóm có thể thu thập khác biệt, rà soát và quyết định xử lý sau.

Để phân biệt rõ kết quả không có thay đổi, có thay đổi và lỗi trong script, có thể dùng:

```bash
terraform plan -detailed-exitcode
```

Với tùy chọn này, mã thoát `0` thường biểu thị plan không có khác biệt; `1` biểu thị lỗi; `2` biểu thị có thay đổi được đề xuất. Pipeline cần xử lý ba trường hợp riêng, tránh coi mã `2` là lỗi thực thi thông thường hoặc coi mã `0` là bằng chứng mọi thuộc tính ngoài phạm vi đều đúng.

Không dùng `-refresh=false` cho một lượt kiểm tra drift thông thường. Tùy chọn này bỏ qua việc đọc lại tài nguyên từ hệ thống đích và có thể khiến plan dựa trên state cũ, làm mất khả năng phát hiện các thay đổi ngoài Terraform.

## 5. Dùng refresh-only để xem thay đổi ở hệ thống đích

Đôi khi mục tiêu trước mắt là cập nhật thông tin state theo tài nguyên hiện tại mà chưa muốn yêu cầu Terraform thay đổi hạ tầng để khớp cấu hình. Terraform hỗ trợ chế độ refresh-only cho tình huống này.

Tạo kế hoạch refresh-only:

```bash
terraform plan -refresh-only
```

Lệnh này đọc lại tài nguyên và hiển thị những cập nhật state cần thiết để phản ánh trạng thái quan sát được. Nó không đề xuất thay đổi trực tiếp các tài nguyên từ cấu hình mong muốn trong lần plan refresh-only đó.

Nếu nhóm xác nhận những thay đổi ngoài hệ thống là hợp lệ và muốn ghi nhận chúng vào state, có thể áp dụng:

```bash
terraform apply -refresh-only
```

Lệnh apply refresh-only cập nhật state để phản ánh trạng thái thực tế được đọc từ provider; nó không thực hiện thay đổi tài nguyên từ cấu hình như một lần apply thông thường. Sau đó, nên chạy một `terraform plan` bình thường để xem cấu hình mong muốn còn khác trạng thái vừa được ghi nhận hay không.

Trước khi cập nhật state, cần xác định drift có được chấp nhận không. Nếu ai đó vừa mở một cổng truy cập trái phép, ghi nhận thay đổi đó vào state không làm cấu hình trở nên an toàn. Cập nhật state chỉ ghi nhận thực tế; nó không tự giải quyết lý do thay đổi.

> Lưu ý: lệnh `terraform refresh` cũ có thể cập nhật state trực tiếp mà không cung cấp bước review plan rõ ràng. Quy trình hiện đại nên ưu tiên `terraform plan -refresh-only` để xem trước và `terraform apply -refresh-only` sau khi đã xác nhận.

## 6. Đọc kết quả và xác định nguồn sai lệch

Khi plan cho thấy khác biệt, không nên lập tức apply. Trước hết cần phân loại nguyên nhân:

| Nguyên nhân | Dấu hiệu có thể thấy | Hướng xử lý |
|---|---|---|
| Thay đổi thủ công | Audit log ghi nhận người dùng hoặc console/API update | Xác minh lý do, cập nhật mã hoặc khôi phục cấu hình |
| Công cụ khác quản lý | Actor là pipeline hoặc service identity khác | Xác định quyền sở hữu resource và tránh hai công cụ cùng ghi |
| Dịch vụ tự điều chỉnh | Thuộc tính thay đổi theo trạng thái hoặc chính sách nền tảng | Xác định đây là thuộc tính động hay cần đưa vào mô hình |
| Thay đổi mã chưa apply | Cấu hình khác state nhưng API vẫn khớp state | Review và apply thay đổi đã được phê duyệt |
| Provider đọc khác kỳ vọng | Giá trị bị chuẩn hóa, thiếu hoặc khác schema | Kiểm tra phiên bản provider, API và tài liệu resource |
| Apply trước bị gián đoạn | Một phần tài nguyên đã thay đổi, state chưa đồng bộ | Kiểm tra API và state, tạo plan mới trước khi tiếp tục |

Audit log của nền tảng giúp tìm actor, thời điểm và API action. Kết hợp thông tin này với commit, pipeline run và plan sẽ giúp phân biệt thay đổi có chủ đích với thay đổi không được phép.

Nếu khác biệt là một ngoại lệ hợp lệ, cần ghi rõ chủ sở hữu, phạm vi, lý do và thời hạn. Nếu thay đổi phải duy trì lâu dài, cập nhật mã IaC để mô tả trạng thái mới rồi review như một thay đổi thông thường. Nếu thay đổi không hợp lệ, lập plan để khôi phục cấu hình sau khi đánh giá tác động.

## 7. Những giới hạn của việc đọc lại hệ thống đích

Đọc API là nguồn thông tin quan trọng, nhưng không phải lúc nào cũng cho thấy toàn bộ trạng thái hoặc hành vi.

### Chỉ đọc được tài nguyên nằm trong phạm vi quản lý

Plan của một root module thường tập trung vào tài nguyên mà state và cấu hình của phạm vi đó biết đến. Tài nguyên được tạo ngoài IaC, tài nguyên ở state khác hoặc dịch vụ bên ngoài có thể không xuất hiện. Muốn phát hiện chúng cần inventory, cloud configuration service hoặc quy trình import và quản lý riêng.

### Provider chỉ đọc những thuộc tính được hỗ trợ

Provider ánh xạ API sang schema của resource. Nếu một thuộc tính không được provider đọc, không được biểu diễn trong schema hoặc không được API cung cấp, Terraform không thể so sánh nó đầy đủ. Phiên bản provider cũ cũng có thể chưa nhận biết một thuộc tính mới của nền tảng.

### Thiếu quyền đọc tạo ra kết quả không đầy đủ

Nếu danh tính thực thi không có quyền mô tả một số tài nguyên hoặc thuộc tính, refresh có thể thất bại. Không nên coi lỗi quyền là “không có drift”. Cần phân biệt kiểm tra thành công, phát hiện có thay đổi và kiểm tra không hoàn tất.

### API có thể có độ trễ hoặc dữ liệu chưa nhất quán

Sau một thay đổi, API đọc có thể chưa trả về giá trị mới ngay lập tức. Một số dịch vụ xử lý bất đồng bộ hoặc có độ trễ nhất quán. Provider có thể thử lại hoặc chờ, nhưng thời gian chờ có giới hạn. Một lượt đọc quá sớm có thể chưa phản ánh trạng thái cuối.

### Thuộc tính động và computed values

Một số thuộc tính được nền tảng tự gán, cập nhật theo trạng thái hoặc thay đổi trong quá trình vận hành. Nếu không phân biệt giá trị do người dùng quản lý với giá trị do dịch vụ quản lý, nhóm có thể nhận nhiều khác biệt không có ý nghĩa hoặc cố áp đặt một giá trị không phù hợp.

### `ignore_changes` làm giảm khả năng nhìn thấy một số khác biệt

Terraform `lifecycle.ignore_changes` yêu cầu Terraform bỏ qua khác biệt của các thuộc tính được chỉ định khi lập kế hoạch cập nhật. Cơ chế này có ích khi một hệ thống khác được phép quản lý một thuộc tính cụ thể, nhưng nó cũng có nghĩa thay đổi của thuộc tính đó có thể không được thể hiện như một đề xuất sửa trong plan thông thường. Chỉ dùng khi có chủ sở hữu rõ ràng và tài liệu giải thích.

### Một lần đọc không chứng minh hành vi runtime

API có thể xác nhận cấu hình security group, nhưng không chứng minh ứng dụng không có lỗ hổng hoặc không bị truy cập qua đường khác. Đọc lại cấu hình cần được kết hợp với kiểm thử, quan sát và đánh giá bảo mật runtime.

## 8. Đọc lại tài nguyên không giống kiểm kê toàn bộ cloud

Terraform refresh tập trung vào các tài nguyên mà Terraform đang quản lý trong state của phạm vi chạy. Nó không phải công cụ inventory tổng thể cho mọi tài nguyên trong account hoặc subscription.

Nếu mục tiêu là tìm tài nguyên được tạo ngoài quy trình IaC, cần kết hợp với công cụ inventory hoặc posture management của nền tảng. Khi phát hiện một tài nguyên chưa được quản lý, nhóm cần quyết định:

- Tài nguyên có hợp lệ và cần tiếp tục tồn tại không?
- Có nên đưa nó vào IaC và state bằng import không?
- Có nên xóa nó theo quy trình được phê duyệt không?
- Ai sở hữu và chịu trách nhiệm vận hành tài nguyên đó?

Không nên tự động import hoặc xóa mọi tài nguyên lạ chỉ vì chúng không xuất hiện trong repository. Tài nguyên có thể thuộc hệ thống khác, được quản lý bởi đội khác hoặc là thành phần dùng chung.

## 9. Quy trình phát hiện drift định kỳ

Một quy trình định kỳ nên ưu tiên khả năng quan sát và an toàn. Có thể tổ chức như sau:

1. Chọn đúng root module, workspace, backend và môi trường cần kiểm tra.
2. Dùng phiên bản Terraform và provider đã được khóa hoặc kiểm soát.
3. Cấp danh tính có quyền đọc tài nguyên và truy cập state; tránh cấp quyền apply nếu job chỉ phát hiện drift.
4. Chạy `terraform plan` hoặc `terraform plan -refresh-only` tùy mục tiêu kiểm tra.
5. Ghi nhận mã thoát, plan summary, thời điểm, commit và phạm vi tài nguyên.
6. Nếu có khác biệt, tạo cảnh báo hoặc ticket cho chủ sở hữu thay vì tự động apply.
7. Đối chiếu audit log và inventory để tìm nguồn thay đổi.
8. Phân loại drift: chấp nhận, cập nhật IaC, khôi phục hoặc chuyển quyền sở hữu.
9. Tạo plan mới và yêu cầu review trước khi sửa hạ tầng.
10. Lưu bằng chứng và theo dõi ngoại lệ đến khi được xử lý.

Lịch chạy có thể hàng ngày hoặc theo mức độ quan trọng và tần suất thay đổi. Production có thể cần kiểm tra thường xuyên hơn, nhưng phải tính đến giới hạn API, thời gian chạy và khả năng khóa state. Tránh để nhiều job refresh/apply chạy đồng thời trên cùng một state.

## 10. Tự động hóa kiểm tra nhưng không tự động sửa mọi drift

Phát hiện và khắc phục là hai quyết định khác nhau. Một job định kỳ có thể chạy plan với quyền đọc, lưu summary và phát cảnh báo khi có thay đổi. Cách này giảm nguy cơ job tự động ghi đè một thay đổi khẩn cấp hoặc hợp lệ.

Chỉ nên tự động khắc phục các trường hợp đã được đánh giá kỹ, có quy tắc rõ ràng, phạm vi giới hạn và cơ chế rollback. Ví dụ, một nhãn chi phí bắt buộc có thể được tự động bổ sung nếu tổ chức xác nhận thao tác đó an toàn. Một thay đổi về network route, IAM, database hoặc storage cần review vì có thể ảnh hưởng đến kết nối, quyền truy cập hoặc dữ liệu.

Trước khi apply để sửa drift, cần xem:

- Plan có thay thế hoặc xóa tài nguyên không?
- Thay đổi có thể gây downtime hoặc mất dữ liệu không?
- Tài nguyên có được công cụ khác quản lý không?
- Ngoại lệ khẩn cấp có đang còn hiệu lực không?
- State có được cập nhật và khóa đúng cách không?
- Có phương án phục hồi nếu thay đổi gây sự cố không?

## 11. Ví dụ: phát hiện thay đổi security group ngoài Terraform

Một module khai báo security group cho máy ứng dụng:

```hcl
resource "aws_security_group" "application" {
  name        = "application-sg"
  description = "Allow HTTPS from approved network"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS from internal range"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
```

Sau khi triển khai, một người vận hành thêm rule SSH từ một dải mạng rộng trên console. State Terraform chưa biết rule này. Khi chạy:

```bash
terraform plan
```

Provider đọc security group hiện tại và Terraform so sánh với cấu hình. Plan có thể đề xuất xóa rule SSH không được khai báo, tùy cách provider biểu diễn và quản lý rule của security group.

Nhóm không nên apply ngay chỉ vì plan muốn xóa rule. Trước tiên cần kiểm tra audit log, xác định ai thêm rule và lý do. Nếu rule là thay đổi khẩn cấp được phê duyệt, cập nhật cấu hình IaC và review; nếu không hợp lệ, xác nhận không có tác động vận hành rồi áp dụng kế hoạch khôi phục. Sau đó chạy plan lại để xác nhận cấu hình và thực tế đã đồng nhất.

Ví dụ này minh họa quy trình phát hiện và quyết định xử lý; schema cụ thể của security group phụ thuộc phiên bản AWS provider và cách nhóm khai báo rule.

## 12. Bằng chứng và chỉ số theo dõi drift

Mỗi lượt kiểm tra nên lưu đủ thông tin để truy vết:

- Thời điểm kiểm tra và định danh job.
- Commit, phiên bản Terraform và provider.
- Môi trường, workspace, root module và state reference.
- Danh tính dùng để đọc hệ thống đích.
- Kết quả plan: không khác biệt, có khác biệt hoặc lỗi.
- Resource/attribute bị ảnh hưởng ở mức không làm lộ bí mật.
- Ticket, người sở hữu và quyết định xử lý.
- Thời điểm phát hiện, thời điểm khắc phục và kết quả kiểm tra lại.

Một số chỉ số hữu ích:

| Chỉ số | Ý nghĩa |
|---|---|
| Số drift được phát hiện | Mức độ thay đổi ngoài quy trình trong phạm vi quan sát |
| Tuổi của drift | Drift tồn tại bao lâu trước khi được xử lý |
| Thời gian phát hiện | Khoảng thời gian từ khi thay đổi xảy ra đến khi được nhận biết |
| Thời gian khắc phục | Khoảng thời gian từ khi phát hiện đến khi đóng xử lý |
| Tỷ lệ kiểm tra thất bại | Mức độ thiếu quyền, lỗi API hoặc vấn đề toolchain |
| Ngoại lệ còn hiệu lực | Số khác biệt đã được chấp thuận và thời hạn còn lại |

Không nên chỉ tối ưu chỉ số “không có drift”. Mục tiêu là phát hiện kịp thời, phân loại đúng và xử lý theo rủi ro. Một số khác biệt là có chủ đích; điều quan trọng là chúng được ghi nhận và kiểm soát.

## 13. Những điểm cần ghi nhớ

- Drift là khác biệt giữa trạng thái thực tế và cấu hình hoặc trạng thái quản lý đã thống nhất.
- Cần phân biệt cấu hình mong muốn, state đã lưu và trạng thái đọc từ API hệ thống đích.
- Terraform refresh dùng provider để đọc lại resource đang được quản lý.
- `terraform plan` mặc định refresh trước khi đề xuất thay đổi; `-refresh=false` làm mất khả năng đọc lại trong lượt plan đó.
- `terraform plan -refresh-only` xem trước cập nhật state theo thực tế; `terraform apply -refresh-only` ghi nhận các cập nhật state đã được chấp thuận.
- Refresh-only không sửa hạ tầng; nó chỉ cập nhật thông tin quản lý trong state.
- Quyền đọc, phạm vi state, provider schema và độ sẵn sàng của API giới hạn khả năng phát hiện.
- `ignore_changes` có thể che khác biệt của thuộc tính được chỉ định khỏi kế hoạch cập nhật thông thường.
- Terraform refresh không phải inventory toàn bộ cloud; tài nguyên ngoài state cần công cụ và quy trình riêng.
- Phát hiện drift không đồng nghĩa phải tự động apply; cần xác định nguyên nhân, chủ sở hữu và tác động trước khi sửa.

Đọc lại hệ thống đích giúp IaC phát hiện những thay đổi mà state cũ không thể hiện. Khi kết hợp plan, refresh-only, quyền đọc phù hợp, audit log và quy trình review, nhóm có thể phát hiện drift sớm mà vẫn kiểm soát được quyết định cập nhật state hoặc khôi phục hạ tầng. Khả năng phát hiện luôn phụ thuộc vào phạm vi và chất lượng dữ liệu quan sát, vì vậy cần kết hợp IaC với inventory, kiểm thử và giám sát liên tục.
