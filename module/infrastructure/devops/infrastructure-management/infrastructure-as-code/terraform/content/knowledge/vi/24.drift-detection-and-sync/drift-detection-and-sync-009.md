# Đối chiếu tài nguyên bị xóa hoặc đổi ngoài Terraform trước khi apply lại

Terraform quản lý tài nguyên thông qua cấu hình HCL, state và API của provider. Trong vận hành thực tế, một người có thể xóa máy ảo trên cloud console, sửa security group bằng CLI, thay đổi tag bằng script hoặc khôi phục một dịch vụ bằng quy trình khẩn cấp. Khi đó, hạ tầng thực tế có thể không còn khớp với cấu hình và state mà Terraform đang lưu.

Trước khi apply lại, nhóm cần xác định tài nguyên nào đã bị xóa, tài nguyên nào đã bị thay đổi, thay đổi đó có được chấp thuận hay không và cấu hình mong muốn cuối cùng là gì. Một plan có thể đề xuất tạo lại tài nguyên đã bị xóa hoặc hoàn nguyên thuộc tính vừa được sửa trực tiếp. Nếu apply ngay mà chưa hiểu nguyên nhân, Terraform có thể phá bỏ một điều chỉnh khẩn cấp, tạo tài nguyên trùng hoặc thay thế một dịch vụ đang được sử dụng.

Bài này hướng dẫn cách đối chiếu HCL, Terraform state và hạ tầng thực tế; đọc plan để nhận diện tài nguyên bị xóa hoặc thay đổi ngoài Terraform; phân biệt hoàn nguyên với chấp nhận drift; sử dụng refresh-only khi cần ghi nhận state; và xây dựng quy trình review trước khi apply.

## 1. Ba nguồn thông tin cần đối chiếu

Khi điều tra một thay đổi ngoài Terraform, hãy phân biệt ba lớp thông tin:

| Nguồn | Nội dung | Vai trò |
| --- | --- | --- |
| Cấu hình HCL | Trạng thái mà nhóm mong muốn | Nguồn khai báo có thể review và version control |
| Terraform state | Binding giữa địa chỉ Terraform và đối tượng từ xa, cùng các thuộc tính đã ghi nhận | Cơ sở để Terraform biết mình đang quản lý đối tượng nào |
| Hạ tầng thực tế | Trạng thái hiện tại được provider đọc qua API | Bằng chứng về những gì đang tồn tại trên cloud hoặc hệ thống đích |

Ba lớp này có thể khác nhau. Ví dụ, HCL khai báo security group chỉ cho phép HTTPS, state vẫn ghi quy tắc cũ, nhưng một người vận hành đã thêm quy tắc SSH trực tiếp trên cloud. Trước lần refresh tiếp theo, Terraform state chưa phản ánh thay đổi đó.

Terraform không phải hệ thống quan sát liên tục. State là ảnh chụp dữ liệu quản lý tại một thời điểm; provider cần đọc API trong các thao tác refresh để phát hiện những thay đổi mà provider hỗ trợ quan sát.

## 2. Tài nguyên bị xóa ngoài Terraform

Giả sử HCL vẫn khai báo một EC2 instance:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id
}
```

Instance đã được tạo và state lưu binding tới ID của nó. Sau đó, một người vận hành xóa instance trực tiếp trên AWS. Lúc này:

- HCL vẫn yêu cầu có instance.
- State vẫn có thể ghi địa chỉ và ID trước đó.
- API của AWS cho biết instance không còn tồn tại.

Khi chạy plan thông thường, Terraform refresh resource qua provider. Nếu provider xác nhận instance đã bị xóa, Terraform nhận ra đối tượng từ xa không còn tồn tại. Vì HCL vẫn khai báo resource, plan có thể đề xuất tạo một instance mới để đáp ứng cấu hình.

Đây thường là hành vi đúng nếu việc xóa là ngoài ý muốn. Nhưng nếu instance bị xóa theo một quyết định kiến trúc đã được phê duyệt, tạo lại nó có thể đi ngược mục tiêu vận hành. Vì vậy, không nên apply chỉ dựa vào dòng tổng kết có chữ create; cần xác định việc xóa có chủ đích hay không.

## 3. Tài nguyên bị thay đổi ngoài Terraform

Một tài nguyên vẫn tồn tại nhưng thuộc tính bị sửa bên ngoài cũng tạo drift. Ví dụ, HCL khai báo:

```hcl
resource "aws_security_group" "application" {
  name        = "application"
  description = "Application ingress"
  vpc_id      = var.vpc_id

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["10.20.0.0/16"]
  }
}
```

Trong một lần xử lý sự cố, người vận hành thêm rule cho phép SSH từ một địa chỉ IP quản trị. Provider đọc được rule mới khi refresh. Plan thông thường có thể đề xuất xóa rule đó vì HCL không khai báo nó.

Nếu rule SSH là một ngoại lệ tạm thời và cần được gỡ bỏ, plan thông thường có thể là hành động cần thiết. Nếu rule được phê duyệt để tồn tại lâu dài, nhóm cần cập nhật HCL theo quy trình review trước khi apply lại.

Đối với thay đổi thuộc tính, kết quả có thể là update tại chỗ hoặc replace resource. Điều này phụ thuộc schema và hành vi của provider; không thể suy ra mức độ ảnh hưởng chỉ từ việc thay đổi có được thực hiện bên ngoài Terraform hay không.

## 4. Plan thông thường giúp phát hiện và đề xuất sửa drift

Lệnh:

```bash
terraform plan
```

mặc định refresh các resource được quản lý trước khi so sánh trạng thái đã đọc với HCL. Sau đó Terraform tính toán các hành động cần thiết để đưa hạ tầng về trạng thái mong muốn.

Plan thông thường có thể cho thấy:

- Resource bị xóa ngoài hệ thống và cần được tạo lại.
- Thuộc tính bị thay đổi và cần cập nhật về giá trị HCL.
- Resource cần thay thế vì thuộc tính thay đổi không thể cập nhật tại chỗ.
- Resource đã bị xóa khỏi HCL nhưng vẫn tồn tại trên cloud và cần được destroy.
- Không có thay đổi cần thực hiện vì trạng thái thực tế đã khớp cấu hình.

Plan chỉ là đề xuất. Nó không tự ghi state mới vào backend và cũng không thay đổi tài nguyên từ xa. Apply mới thực hiện những hành động đã được chấp thuận.

## 5. Đọc ký hiệu hành động trong plan

Các ký hiệu thường gặp trong plan:

| Ký hiệu | Ý nghĩa khái quát |
| --- | --- |
| `+` | Tạo resource |
| `~` | Cập nhật resource tại chỗ |
| `-` | Xóa resource |
| `-/+` | Xóa rồi tạo lại resource |
| `+/-` | Tạo resource mới trước rồi mới xóa resource cũ, khi lifecycle và provider cho phép |
| `<=` | Đọc data source |

Khi tài nguyên bị xóa ngoài Terraform nhưng HCL vẫn khai báo, plan thường đề xuất tạo lại resource. Khi một thuộc tính bị thay đổi, plan có thể hiển thị một hoặc nhiều dòng thuộc tính có dấu `~`, hoặc đánh dấu replacement nếu provider yêu cầu.

Không chỉ nhìn ký hiệu tổng quát. Hãy đọc phần thuộc tính thay đổi, lý do replacement và địa chỉ resource đầy đủ. Với resource có `count` hoặc `for_each`, xác nhận đúng instance key để tránh nhầm tài nguyên.

## 6. Xác nhận đúng workspace, backend và địa chỉ resource

Trước khi điều tra, hãy xác nhận Terraform đang làm việc với đúng root module, workspace và backend. Cùng một cấu hình có thể quản lý state khác nhau cho development, staging và production.

Các lệnh quan sát thường dùng:

```bash
terraform workspace show
terraform state list
terraform state show aws_instance.application
```

`terraform workspace show` cho biết workspace hiện tại. `terraform state list` liệt kê địa chỉ đang được state quản lý. `terraform state show` hiển thị các thuộc tính state của một địa chỉ cụ thể.

Nếu dự án dùng backend phân tách theo tài khoản, region, key hoặc workspace, xác nhận cấu hình backend và danh tính cloud đang được dùng. Không suy ra môi trường chỉ từ tên thư mục hoặc tên branch.

Một lỗi phổ biến là chạy plan trong workspace không đúng. Khi đó Terraform có thể đề xuất tạo lại hàng loạt tài nguyên vì state của môi trường cần kiểm tra không được nạp.

## 7. Đối chiếu bằng chứng thay đổi ngoài Terraform

Plan cho biết Terraform nhìn thấy khác biệt gì, nhưng thường không cho biết ai đã thực hiện thay đổi và vì sao. Hãy đối chiếu với nguồn bằng chứng vận hành:

- Cloud audit log, chẳng hạn CloudTrail hoặc Activity Log.
- Ticket, incident record hoặc change request.
- Lịch sử lệnh của công cụ tự động có kiểm soát.
- Log của hệ thống triển khai khác có quyền chỉnh sửa tài nguyên.
- Trao đổi với người sở hữu dịch vụ hoặc người trực xử lý sự cố.
- Metadata và tag trên tài nguyên nếu tổ chức dùng chúng để ghi nhận change owner.

Ghi lại thời điểm thay đổi, principal thực hiện, đối tượng bị ảnh hưởng, thuộc tính trước/sau và lý do. Nếu chưa xác định được nguồn gốc, coi đó là thay đổi chưa được giải thích và tiếp tục điều tra trước khi apply.

## 8. Quyết định hoàn nguyên hay chấp nhận thay đổi

Mỗi drift cần một quyết định rõ ràng:

| Tình huống | Quyết định thường phù hợp | Hành động tiếp theo |
| --- | --- | --- |
| Thay đổi trái quy trình, không được phê duyệt | Hoàn nguyên | Giữ HCL đã duyệt, review normal plan |
| Thay đổi khẩn cấp được chấp thuận và cần duy trì | Chấp nhận thay đổi | Cập nhật HCL, review plan mới |
| Tài nguyên bị xóa nhầm | Khôi phục | Giữ resource block, review plan tạo lại |
| Tài nguyên bị xóa theo thiết kế mới | Chấp nhận việc loại bỏ | Cập nhật HCL, xác nhận state và plan |
| Chưa rõ nguồn gốc hoặc ảnh hưởng | Chưa apply | Thu thập thêm bằng chứng và phối hợp owner |

Không nên coi trạng thái hiện tại trên cloud là trạng thái mong muốn chỉ vì nó đang tồn tại. Cũng không nên tự động hoàn nguyên mọi thay đổi ngoài Terraform khi có thể đó là một biện pháp khẩn cấp đã được phê duyệt.

## 9. Nếu tài nguyên bị xóa nhầm và cần tạo lại

Khi việc xóa là ngoài ý muốn và HCL vẫn mô tả đúng tài nguyên cần có, plan thông thường thường là cách phù hợp để xem Terraform sẽ tạo lại đối tượng như thế nào.

Quy trình:

1. Xác nhận đúng tài nguyên và đúng môi trường.
2. Kiểm tra audit log và xác nhận việc xóa không phải thay đổi đã được phê duyệt.
3. Xem HCL để chắc chắn resource block vẫn là cấu hình mong muốn.
4. Chạy plan thông thường.
5. Review thuộc tính của resource sắp được tạo, dependency và dữ liệu cần phục hồi.
6. Đánh giá tên, địa chỉ, DNS, volume, snapshot, backup và các liên kết tới hệ thống khác.
7. Apply sau khi có phê duyệt phù hợp.
8. Kiểm tra tài nguyên mới, state và dịch vụ phụ thuộc.

Tạo lại resource không nhất thiết khôi phục dữ liệu cũ. Ví dụ tạo lại database hoặc volume trống có thể gây mất khả năng truy cập dữ liệu. Trước khi apply, phải xác định quy trình restore từ backup/snapshot và kiểm tra liệu resource cũ có thể phục hồi hay không.

## 10. Nếu tài nguyên bị xóa có chủ đích

Nếu nhóm đã quyết định loại bỏ tài nguyên, cần thể hiện quyết định đó trong HCL. Ví dụ, resource block được xóa hoặc điều kiện `count`/`for_each` được cập nhật để không còn tạo instance đó.

Có hai cách lập kế hoạch thường dùng:

- Cập nhật HCL để không còn khai báo tài nguyên, rồi chạy plan thông thường để xem kết quả.
- Nếu cần ghi nhận việc tài nguyên đã biến mất vào state trước, tạo refresh-only plan, review và apply; sau đó cập nhật HCL và chạy normal plan.

Khi provider xác nhận resource đã bị xóa, refresh-only plan có thể đề xuất loại binding tương ứng khỏi state. Sau khi apply refresh-only, HCL vẫn có thể chứa resource block. Nếu không cập nhật HCL, normal plan tiếp theo có thể đề xuất tạo lại resource.

Do đó, refresh-only không phải thao tác thay thế cho việc cập nhật cấu hình. Quyết định loại bỏ tài nguyên phải được phản ánh trong HCL và review như một thay đổi kiến trúc.

## 11. Nếu thuộc tính bị thay đổi và cần hoàn nguyên

Nếu thay đổi ngoài Terraform không được chấp thuận, giữ HCL đã được review làm nguồn mong muốn. Chạy:

```bash
terraform plan -out=restore.tfplan
terraform show restore.tfplan
```

Đọc kỹ thuộc tính mà Terraform đề xuất sửa. Nếu provider đánh dấu resource cần replacement, hãy xác định:

- Thuộc tính nào buộc replacement.
- Resource cũ có bị gián đoạn hay mất dữ liệu không.
- Có thể dùng `create_before_destroy` an toàn hay không.
- Tên hoặc giới hạn quota có cho phép tạo resource thay thế trước không.
- Các resource phụ thuộc có bị thay đổi địa chỉ hoặc tham chiếu không.

Chỉ apply khi nhóm hiểu rõ hành động và đã có phương án xử lý downtime, backup hoặc chuyển traffic nếu cần. Việc hoàn nguyên drift có thể tác động lớn hơn một lần update tại chỗ.

## 12. Nếu thuộc tính bị thay đổi và cần giữ lại

Khi thay đổi ngoài Terraform đã được chấp thuận và cần duy trì, hãy cập nhật HCL để mô tả trạng thái mong muốn mới. Không chỉnh trực tiếp state để che khác biệt giữa cấu hình và thực tế.

Ví dụ, một thay đổi khẩn cấp đã tăng instance type từ `t3.small` lên `t3.medium` và được phê duyệt:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.medium"
  subnet_id     = var.subnet_id
}
```

Quy trình:

1. Tạo pull request cập nhật HCL cùng lý do thay đổi.
2. Ghi nhận change/incident reference nếu tổ chức yêu cầu.
3. Chạy plan sau khi cấu hình mới đã có mặt.
4. Xác nhận Terraform không đề xuất hoàn nguyên thay đổi đã được chấp thuận.
5. Kiểm tra các thuộc tính khác vẫn đúng.
6. Review và merge theo quy trình.
7. Apply plan phù hợp và kiểm tra state sau triển khai.

Nếu cần xem trước state sẽ phản ánh thay đổi như thế nào trước khi cập nhật HCL, có thể dùng refresh-only. Tuy nhiên, sau khi ghi state, vẫn phải cập nhật HCL để các lần plan sau không cố đưa tài nguyên về giá trị cũ.

## 13. Dùng refresh-only để ghi nhận trạng thái thực tế

Lệnh:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

tạo một kế hoạch chỉ cập nhật state và output theo trạng thái mà provider đọc được. Nó không đề xuất update, create hoặc destroy tài nguyên từ xa.

Refresh-only hữu ích khi:

- Nhóm đã xác nhận một thay đổi ngoài Terraform là có chủ đích.
- Muốn xem các thuộc tính nào sẽ được ghi nhận vào state.
- Một resource bị xóa và nhóm muốn xem binding nào sẽ được loại khỏi state.
- Muốn tách quyết định đồng bộ state khỏi quyết định thay đổi hạ tầng.

Chỉ chạy plan chưa ghi state. Sau khi review, có thể apply plan đã lưu:

```bash
terraform apply refresh.tfplan
```

Apply refresh-only cập nhật state và output theo kế hoạch. Nó không sửa HCL. Sau đó cần cập nhật HCL nếu nhóm quyết định giữ thay đổi thực tế làm trạng thái mong muốn.

## 14. Không dùng refresh-only để che drift chưa được quyết định

Apply refresh-only không làm cho drift tự biến mất khỏi cấu hình. Nếu HCL vẫn yêu cầu giá trị cũ, normal plan tiếp theo có thể đề xuất hoàn nguyên.

Ví dụ:

- HCL yêu cầu `instance_type = "t3.small"`.
- Hạ tầng thực tế đã được đổi thành `t3.medium`.
- Refresh-only apply ghi `t3.medium` vào state.
- HCL vẫn yêu cầu `t3.small`.

Normal plan tiếp theo có thể đề xuất đổi instance về `t3.small`. Nếu quyết định giữ `t3.medium`, hãy cập nhật HCL trước khi coi quy trình đồng bộ là hoàn tất.

Không dùng refresh-only chỉ để làm cho state trông giống cloud mà không có quyết định về nguồn cấu hình. State và HCL cần được quản lý như hai phần của cùng một quy trình thay đổi.

## 15. Tài nguyên đã bị xóa nhưng HCL cũng đã thay đổi

Một trường hợp dễ xử lý nhầm là tài nguyên đã bị xóa ngoài cloud và cùng lúc pull request xóa resource block khỏi HCL.

Nếu việc loại bỏ đã được phê duyệt, normal plan có thể refresh và nhận ra resource không còn tồn tại, sau đó không cần tạo lại vì HCL cũng không còn yêu cầu resource. Nếu resource vẫn tồn tại thực tế, plan sẽ đề xuất destroy để đáp ứng cấu hình mới.

Hãy phân biệt hai trường hợp:

| Trạng thái thực tế | HCL sau thay đổi | Kết quả thường gặp |
| --- | --- | --- |
| Resource không còn tồn tại | Resource block đã bị loại bỏ | Không cần tạo lại; refresh cập nhật state |
| Resource vẫn tồn tại | Resource block đã bị loại bỏ | Plan đề xuất destroy resource |

Không xóa binding khỏi state bằng tay chỉ để tránh nhìn thấy một hành động destroy. Nếu resource vẫn tồn tại và nhóm muốn ngừng quản lý nó mà không xóa đối tượng, cần thiết kế quy trình chuyển ownership hoặc dùng `removed` block với `destroy = false` (được hỗ trợ từ Terraform 1.7.0) để Terraform ngừng quản lý nhưng giữ lại resource từ xa.

## 16. Nếu tài nguyên được tạo ngoài Terraform

Một người có thể tạo resource trực tiếp trên cloud trong khi HCL cũng đã khai báo resource đó nhưng state chưa quản lý đối tượng. Khi chạy plan, Terraform có thể đề xuất tạo thêm một đối tượng mới. Nếu tên hoặc định danh đã tồn tại, apply có thể thất bại hoặc gây trùng lặp.

Trước khi apply:

1. Xác nhận đối tượng đang tồn tại có đúng là tài nguyên mà HCL muốn quản lý không.
2. Kiểm tra ID, account, region, network và các thuộc tính nhận diện.
3. Nếu đúng là cùng đối tượng, dùng quy trình import phù hợp để đưa nó vào state.
4. Review plan sau import để biết Terraform sẽ update gì nhằm khớp HCL.
5. Nếu không phải cùng đối tượng, xác định cách xử lý tên/định danh trước khi tạo mới.

Terraform hỗ trợ `import` block trong cấu hình từ phiên bản 1.5.0. Với quy trình khác, có thể dùng `terraform import` để ghi binding vào state. Import chỉ đưa đối tượng vào state; nó không tự làm HCL khớp với mọi thuộc tính thực tế.

## 17. Đọc plan artifact và kiểm tra thay đổi có ý nghĩa

Trong môi trường quan trọng, lưu plan để review:

```bash
terraform plan -out=review.tfplan
terraform show review.tfplan
```

Reviewer nên kiểm tra:

- Địa chỉ resource và workspace có đúng không?
- Resource nào bị phát hiện đã mất?
- Resource nào có thuộc tính drift?
- Hành động là create, update, replace hay destroy?
- Giá trị nào là computed hoặc chưa biết trước apply?
- Thay đổi có khớp change request không?
- Có hành động nào ngoài phạm vi ticket không?
- Có nguy cơ mất dữ liệu hoặc gián đoạn dịch vụ không?

Plan file có thể chứa dữ liệu nhạy cảm từ cấu hình và state. Lưu trữ artifact với quyền truy cập hạn chế, thời hạn lưu phù hợp và không đưa nội dung đầy đủ vào log công khai.

## 18. Plan đã lưu có thể trở nên cũ

Một plan được tạo tại thời điểm T1 phản ánh cấu hình, state và thông tin provider mà Terraform đọc được tại thời điểm đó. Nếu có người tiếp tục thay đổi tài nguyên ngoài Terraform sau khi plan được tạo, plan có thể không còn phản ánh trạng thái hiện tại.

Khi apply một saved plan, Terraform dùng kế hoạch đã được tạo và kiểm tra tính hợp lệ của state liên quan; không nên coi đó là một lần refresh mới toàn diện đối với mọi thay đổi ngoài hệ thống kể từ T1.

Nếu phát hiện có thay đổi mới sau khi plan:

1. Dừng việc apply plan cũ.
2. Xác minh thay đổi mới và người sở hữu tài nguyên.
3. Refresh/plan lại từ trạng thái hiện tại.
4. Review lại toàn bộ hành động.
5. Chỉ apply artifact mới đã được chấp thuận.

Khoảng thời gian giữa plan và apply càng dài, nguy cơ môi trường thay đổi càng cao. Với hạ tầng thường xuyên có thay đổi ngoài Terraform, cần rút ngắn thời gian review và phối hợp chặt chẽ giữa các nhóm.

## 19. State locking không ngăn thay đổi từ cloud console

Backend có hỗ trợ state locking giúp tránh nhiều tiến trình Terraform đồng thời ghi cùng một state. Tuy nhiên, state lock không khóa API của cloud và không ngăn người dùng thay đổi tài nguyên qua console hoặc một công cụ khác.

Vì vậy:

- Kiểm tra có pipeline Terraform khác đang chạy hay không.
- Phối hợp với người xử lý incident trước khi apply.
- Không dùng `-lock=false` chỉ để vượt qua lock conflict.
- Không dùng `force-unlock` nếu chưa xác minh tiến trình giữ lock đã kết thúc.
- Nếu tài nguyên tiếp tục thay đổi, tạo plan mới sau khi trạng thái ổn định.

Nếu có nhiều workspace hoặc backend, mỗi state cần được xác định riêng. Không dùng kết quả plan từ một workspace để kết luận cho workspace khác.

## 20. Bảo vệ state trước thao tác điều chỉnh

Trước khi thực hiện thay đổi state có ảnh hưởng lớn, hãy theo quy trình backup của backend. Với backend phù hợp, có thể đọc bản state hiện tại bằng:

```bash
terraform state pull
```

Lưu ý rằng state có thể chứa mật khẩu, token, endpoint nội bộ và các giá trị nhạy cảm khác. Chỉ lưu bản backup ở vị trí được kiểm soát truy cập và mã hóa theo chính sách tổ chức.

Không chỉnh sửa JSON state thủ công để sửa drift thông thường. Dùng plan/apply, refresh-only, import hoặc quy trình state migration được Terraform hỗ trợ. Nếu state bị hỏng, thực hiện phục hồi theo hướng dẫn backend và có bản backup đã xác minh.

## 21. Những tùy chọn không nên dùng để bỏ qua drift

Một số tùy chọn có thể làm thay đổi cách Terraform lập kế hoạch nhưng không giải quyết nguyên nhân drift:

| Tùy chọn/cơ chế | Tác dụng | Vì sao không nên dùng để né review |
| --- | --- | --- |
| `-refresh=false` | Bỏ qua refresh trong plan thông thường | Có thể lập kế hoạch dựa trên state cũ và bỏ sót thay đổi thực tế |
| `-target` | Giới hạn thao tác vào một phần dependency graph | Có thể bỏ qua thay đổi liên quan và tạo cảm giác đã xử lý xong drift |
| `-lock=false` | Bỏ state lock | Tăng nguy cơ ghi đè state khi có tiến trình khác |
| `terraform state rm` | Xóa binding khỏi state, không xóa resource từ xa | Resource vẫn tồn tại và có thể bị tạo lại hoặc mất ownership |
| `ignore_changes` | Bỏ qua thay đổi của thuộc tính được chỉ định trong kế hoạch | Có thể che giấu drift nếu ownership không rõ ràng |

Các cơ chế này có tình huống sử dụng riêng. Chỉ dùng khi đã hiểu tác động và có quyết định kỹ thuật rõ ràng; không dùng như cách làm cho plan trông sạch hơn.

## 22. Lưu ý với prevent_destroy và replacement

`lifecycle.prevent_destroy` có thể chặn một kế hoạch Terraform định destroy resource khi resource vẫn còn được quản lý trong cấu hình. Nó là một lớp bảo vệ cho một số thao tác destroy do Terraform lập kế hoạch.

Nó không ngăn người dùng xóa resource trực tiếp trên cloud. Nếu resource đã bị xóa ngoài Terraform, `prevent_destroy` không thể khôi phục đối tượng đó và cũng không biến việc tạo lại thành một thao tác an toàn.

Khi plan đề xuất replacement:

- Đọc thuộc tính buộc replacement.
- Kiểm tra backup và khả năng phục hồi.
- Đánh giá `create_before_destroy` có khả thi với tên, quota và dependency không.
- Xác định downtime và tác động tới consumer.
- Kiểm tra resource phụ thuộc có bị thay đổi theo không.

Không coi `prevent_destroy` là bản thay thế cho backup, change approval hoặc kiểm tra plan.

## 23. Quy trình đối chiếu trước khi apply lại

Một quy trình có thể dùng cho cả resource bị xóa và resource bị thay đổi:

1. **Xác định phạm vi:** đúng repository, root module, backend, workspace, account và region.
2. **Đọc state:** dùng `terraform state list` và `terraform state show` để xác định địa chỉ/ID đang được quản lý.
3. **Thu thập bằng chứng:** audit log, incident, change request và trao đổi với owner.
4. **Refresh và lập plan:** chạy normal plan để phát hiện drift và xem Terraform muốn làm gì.
5. **Phân loại:** resource bị xóa, thuộc tính bị đổi, resource được tạo ngoài Terraform hay khác biệt do provider.
6. **Quyết định:** hoàn nguyên, giữ thay đổi, khôi phục resource hay loại bỏ resource.
7. **Cập nhật nguồn mong muốn:** sửa HCL qua pull request nếu quyết định thay đổi trạng thái chuẩn.
8. **Review plan:** xác nhận hành động và tác động dữ liệu/dịch vụ.
9. **Phê duyệt và apply:** dùng đúng plan đã review trong khoảng thời gian phù hợp.
10. **Đối chiếu sau apply:** kiểm tra state, tài nguyên thực tế, output và dịch vụ phụ thuộc.
11. **Ghi nhận kết quả:** cập nhật ticket/incident và đóng ngoại lệ.

Nếu mục tiêu chỉ là ghi nhận trạng thái thực tế trước khi cập nhật HCL, chèn bước refresh-only plan/review/apply trước bước cập nhật nguồn mong muốn. Sau đó vẫn cần normal plan để xác nhận cấu hình và hạ tầng đã hội tụ.

## 24. Ví dụ luồng quyết định

```mermaid
flowchart TD
  A[Phát hiện resource bị xóa hoặc thay đổi] --> B[Xác nhận workspace, state và audit log]
  B --> C[Chạy normal plan để đọc drift]
  C --> D{Thay đổi ngoài Terraform có được duyệt?}
  D -->|Không| E[Giữ HCL đã duyệt]
  E --> F[Review kế hoạch khôi phục hoặc hoàn nguyên]
  F --> G[Apply khi được phê duyệt]
  D -->|Có| H[Quyết định giữ hay loại bỏ resource]
  H --> I[Cập nhật HCL qua pull request]
  I --> J[Chạy plan mới và review]
  J --> K[Apply đúng kế hoạch đã duyệt]
  G --> L[Kiểm tra state và dịch vụ]
  K --> L
```

Nếu cần tách việc ghi nhận drift vào state, nhóm có thể tạo refresh-only plan trước khi cập nhật HCL. Sơ đồ tập trung vào quyết định sở hữu trạng thái cuối cùng; mọi thay đổi state và hạ tầng vẫn cần được review riêng.

## 25. Checklist trước khi apply

- [ ] Đúng root module, backend, workspace, cloud account và region.
- [ ] Đã xác định tài nguyên và địa chỉ Terraform liên quan.
- [ ] Đã xác minh tài nguyên thực tế còn tồn tại hay đã bị xóa.
- [ ] Đã đối chiếu thay đổi với audit log, ticket hoặc incident.
- [ ] Đã xác định người sở hữu và quyết định giữ/hoàn nguyên.
- [ ] Đã đọc đầy đủ plan, gồm update, create, destroy và replacement.
- [ ] Đã đánh giá backup, dữ liệu, downtime và dependency.
- [ ] HCL đã được cập nhật nếu trạng thái mong muốn thay đổi.
- [ ] Không dùng `-refresh=false` hoặc `-target` để che khuất thay đổi liên quan.
- [ ] Không có tiến trình Terraform xung đột trên cùng state.
- [ ] Plan artifact còn phù hợp với state và môi trường hiện tại.
- [ ] Apply đúng plan đã review và được phê duyệt.
- [ ] Đã kiểm tra state và dịch vụ sau apply.
- [ ] Đã ghi lại kết quả vào change/incident record.

## 26. Tự kiểm tra mức độ hiểu bài

1. HCL, state và hạ tầng thực tế khác nhau ở vai trò nào?
2. Khi resource bị xóa ngoài Terraform nhưng HCL vẫn khai báo, normal plan thường đề xuất gì?
3. Vì sao không nên apply ngay khi thấy Terraform đề xuất tạo lại resource?
4. Khi một thuộc tính bị đổi ngoài Terraform, plan có thể đề xuất update hay replacement trong trường hợp nào?
5. Làm thế nào xác định thay đổi ngoài Terraform có được phê duyệt?
6. Khi nào nên dùng refresh-only để ghi nhận state?
7. Vì sao apply refresh-only không cập nhật HCL?
8. Nếu resource đã bị xóa và nhóm cũng muốn loại bỏ nó khỏi cấu hình, cần thay đổi gì?
9. Vì sao state locking không ngăn được thay đổi từ cloud console?
10. Điều gì có thể khiến saved plan không còn phù hợp trước lúc apply?
11. Khi resource được tạo ngoài Terraform, vì sao cần xem xét import trước khi apply?
12. Những rủi ro nào cần đánh giá khi plan đề xuất replacement?

Khi trả lời được các câu hỏi này, người học có thể nhận diện tài nguyên bị xóa hoặc thay đổi ngoài Terraform, xác minh nguyên nhân, chọn giữa hoàn nguyên và chấp nhận drift, rồi apply lại theo một quy trình có kiểm soát.
