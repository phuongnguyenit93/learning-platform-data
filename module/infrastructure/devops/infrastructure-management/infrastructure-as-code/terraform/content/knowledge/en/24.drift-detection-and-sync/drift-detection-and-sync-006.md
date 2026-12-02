# Cập nhật cấu hình để ghi nhận thay đổi hợp lệ mà không che giấu sai lệch

## Drift xuất hiện khi thực tế khác với cấu hình hoặc state

Terraform quản lý hạ tầng thông qua ba lớp thông tin có liên quan nhưng không giống nhau:

- **Cấu hình HCL** mô tả trạng thái mong muốn mà nhóm đã khai báo.
- **State** lưu binding giữa resource address và đối tượng thật, cùng các thuộc tính Terraform đã biết ở lần làm việc gần nhất.
- **Hạ tầng thực tế** là trạng thái hiện tại trên cloud hoặc hệ thống đích, có thể đã thay đổi bởi Terraform, người vận hành hoặc công cụ khác.

Drift là sai khác giữa trạng thái thực tế và trạng thái Terraform đang kỳ vọng hoặc ghi nhận. Drift có thể xuất hiện khi người vận hành sửa resource trên cloud console, một pipeline khác thay đổi thuộc tính, một policy tự động cập nhật tag, hoặc một tài nguyên bị xóa ngoài Terraform.

Không phải mọi thay đổi ngoài Terraform đều là lỗi. Có thể một thay đổi đã được phê duyệt và cần trở thành trạng thái mong muốn mới. Khi đó, cần cập nhật HCL và đồng bộ state theo quy trình có review. Ngược lại, nếu thay đổi không được phê duyệt, cần điều tra và đưa hạ tầng về trạng thái được quản lý. Cập nhật state một cách máy móc có thể làm Terraform ngừng phát hiện sai lệch; cập nhật HCL mà không hiểu nguồn thay đổi có thể hợp thức hóa một thay đổi không an toàn.

Trong module **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM**, xử lý drift phải bắt đầu bằng việc xác định nguồn sự thật và quyền sở hữu của thuộc tính. Mục tiêu là ghi nhận những thay đổi hợp lệ trong cấu hình, đồng thời giữ khả năng phát hiện các thay đổi trái phép hoặc chưa được giải thích.

## Phân biệt cập nhật HCL, refresh state và reconcile hạ tầng

Ba hành động thường bị nhầm lẫn:

| Hành động | Thay đổi gì? | Có sửa hạ tầng thật không? | Mục đích |
|---|---|---|---|
| Cập nhật HCL | Thay đổi trạng thái mong muốn trong mã nguồn | Không, cho đến khi apply một plan có thay đổi resource | Ghi nhận quyết định mới đã được phê duyệt |
| Refresh state | Đọc trạng thái từ provider và cập nhật thông tin Terraform lưu trong state | Không | Đồng bộ state với trạng thái hiện tại của đối tượng thật |
| Normal plan/apply | So sánh HCL với trạng thái thực tế đã refresh và thực hiện thay đổi cần thiết | Có thể, khi apply | Đưa hạ tầng về trạng thái HCL mong muốn |

`terraform plan` thông thường refresh thông tin resource từ provider trước khi tính toán thay đổi, trừ khi chủ động tắt refresh. Vì vậy, plan là một trong những cách phát hiện drift quan trọng. `terraform plan -refresh-only` tập trung vào các khác biệt cần ghi nhận vào state mà không đề xuất thay đổi resource trên nền tảng. Sau khi review, `terraform apply -refresh-only` hoặc apply saved plan refresh-only sẽ cập nhật state, nhưng không sửa HCL.

Refresh-only không phải là cách làm cho một thay đổi trái phép trở thành hợp lệ. Nếu HCL vẫn mô tả giá trị cũ, normal plan sau đó có thể đề xuất đưa resource trở lại giá trị cũ. Muốn giữ một thay đổi đã được phê duyệt, phải cập nhật HCL để mô tả trạng thái mong muốn mới rồi xác minh bằng normal plan.

## Xác định nguồn sự thật trước khi đồng bộ

Trước khi chấp nhận một thay đổi bên ngoài Terraform, cần xác định ai có quyền quyết định trạng thái mong muốn.

Ví dụ, một EC2 instance đang dùng `t3.small`. Trong một sự cố đã được phê duyệt, đội vận hành đổi instance type trên AWS console thành `t3.medium` để đáp ứng tải. Terraform vẫn khai báo `t3.small`.

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.small"
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-api"
    Environment = "production"
  }
}
```

Trước khi cập nhật mã, hãy xác minh:

- Thay đổi có ticket, approval hoặc quyết định vận hành hợp lệ không?
- Ai đã thực hiện và vì sao?
- Thuộc tính nào thực sự thay đổi trên remote object?
- Thay đổi có ảnh hưởng chi phí, hiệu năng, bảo mật, khả năng tương thích hoặc SLA không?
- Thuộc tính đó do Terraform quản lý hay được giao cho một hệ thống khác quản lý?
- Có thay đổi liên quan ở resource phụ thuộc hoặc hệ thống khác không?

Nếu việc tăng instance type đã được chấp thuận và cần duy trì, HCL phải được cập nhật để phản ánh `t3.medium`. Nếu thay đổi chưa được phê duyệt, không nên cập nhật HCL chỉ để plan trở nên sạch; cần điều tra, khôi phục giá trị mong muốn theo quy trình hoặc xin quyết định chính thức.

## Quy trình phát hiện drift bằng normal plan

Normal plan là cách kiểm tra cấu hình mong muốn so với hạ tầng hiện tại. Ví dụ:

```bash
terraform workspace show
terraform plan -detailed-exitcode
```

`-detailed-exitcode` giúp pipeline phân biệt kết quả:

| Exit code | Ý nghĩa |
|---|---|
| `0` | Plan thành công và không có thay đổi được đề xuất |
| `1` | Lỗi khi lập kế hoạch |
| `2` | Plan thành công và có thay đổi được đề xuất |

Exit code `2` không tự nói rằng thay đổi đến từ drift hay từ HCL mới. Cần đọc plan theo từng resource address và thuộc tính. Plan có thể chứa đồng thời thay đổi do cấu hình và sai lệch đã xảy ra ngoài Terraform.

Khi review, phân loại từng thay đổi:

1. **Thay đổi do HCL:** người viết vừa sửa input, module, resource hoặc lifecycle.
2. **Drift ngoài Terraform:** trạng thái remote khác state/HCL do tác nhân bên ngoài.
3. **Thay đổi do provider/API:** provider chuẩn hóa giá trị, API trả dữ liệu mới hoặc schema thay đổi.
4. **Tài nguyên bị mất:** remote object đã bị xóa hoặc không còn truy cập được.
5. **Sai phạm vi:** đang chọn nhầm backend, workspace, account, region hoặc credential.

Không apply chỉ vì plan chạy thành công. Một plan có thể hợp lệ nhưng chứa replacement, destroy hoặc thay đổi bảo mật không mong muốn.

## Dùng refresh-only để xem những gì đã thay đổi bên ngoài

Refresh-only mode cho phép xem những cập nhật state mà Terraform có thể ghi nhận từ provider mà không đề xuất sửa resource thật. Tạo plan riêng:

```bash
terraform plan -refresh-only -out=drift-refresh.tfplan
```

Đọc plan:

```bash
terraform show drift-refresh.tfplan
```

Plan refresh-only có thể cho thấy thuộc tính đã thay đổi ngoài Terraform, resource bị xóa hoặc output cần được cập nhật. Nó giúp tách câu hỏi “provider đang quan sát thấy gì?” khỏi câu hỏi “Terraform sẽ thay đổi hạ tầng như thế nào để khớp HCL?”.

Nếu kết quả phù hợp và việc cập nhật state đã được phê duyệt, áp dụng đúng saved plan:

```bash
terraform apply drift-refresh.tfplan
```

Hoặc trong một quy trình tương tác có review trực tiếp:

```bash
terraform apply -refresh-only
```

Refresh-only apply cập nhật state để phản ánh trạng thái remote. Nó không thay đổi cấu hình HCL và không thực hiện các thao tác create/update/destroy trên hạ tầng. Nếu HCL chưa được cập nhật để phản ánh thay đổi được chấp nhận, normal plan tiếp theo có thể đề xuất hoàn nguyên thay đổi đó.

Lệnh `terraform refresh` cũ không nên là lựa chọn mặc định trong quy trình hiện đại. Dùng `terraform plan -refresh-only` để review trước, rồi apply refresh-only đã được phê duyệt để cập nhật state.

## Ghi nhận thay đổi hợp lệ trong HCL

Giả sử việc đổi instance type thành `t3.medium` đã được chấp thuận và sẽ duy trì. Cập nhật cấu hình:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = "t3.medium"
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-api"
    Environment = "production"
  }
}
```

Thay đổi này ghi nhận quyết định mới trong source control. Sau khi cập nhật HCL, có thể tạo refresh-only plan để xác minh state sẽ được cập nhật theo remote, rồi apply saved plan đã review. Tiếp theo chạy normal plan:

```bash
terraform plan -detailed-exitcode
```

Nếu remote instance đang thực sự dùng `t3.medium`, cấu hình mới mô tả đúng trạng thái đó và không còn thay đổi hạ tầng cần thực hiện. Nếu plan vẫn đề xuất thay đổi, hãy xác định thuộc tính hoặc dependency nào chưa khớp; không chỉnh `ignore_changes` chỉ để làm biến mất diff.

Trong một số trường hợp, có thể cập nhật HCL trước rồi chạy normal plan. Normal plan sẽ refresh trạng thái hiện tại và so sánh với cấu hình mới. Tuy nhiên, nếu mục tiêu là tách riêng việc cập nhật state khỏi mọi hành động resource, refresh-only plan/apply giúp reviewer nhìn rõ phạm vi đồng bộ state hơn.

## Quy trình xử lý một thay đổi ngoài Terraform

Một workflow an toàn cho thay đổi đã được phê duyệt:

1. **Phát hiện:** chạy normal plan hoặc refresh-only plan để xác định resource và thuộc tính bị drift.
2. **Xác minh:** kiểm tra remote object, log, ticket và người thực hiện; xác nhận account, region, backend và workspace.
3. **Phân loại:** quyết định giữ thay đổi, hoàn nguyên thay đổi hay chuyển ownership thuộc tính sang một hệ thống khác.
4. **Phê duyệt:** ghi nhận quyết định, phạm vi và tác động trước khi cập nhật source of truth.
5. **Cập nhật HCL:** thay đổi đúng thuộc tính đã được chấp thuận, giữ các thuộc tính khác và review diff trong Git.
6. **Backup:** sao lưu state hiện tại trong vùng được bảo vệ trước thao tác đồng bộ state quan trọng.
7. **Refresh-only review:** tạo `terraform plan -refresh-only`, đọc từng thay đổi state và xác nhận không có sai lệch chưa giải thích.
8. **Đồng bộ state:** apply saved refresh-only plan đã được phê duyệt.
9. **Normal plan:** chạy plan thông thường để xác nhận HCL và remote object đã khớp, không có thay đổi hạ tầng ngoài dự kiến.
10. **Đóng thay đổi:** lưu lại plan, approval, người thực hiện và kết quả kiểm tra theo quy trình audit.

Nếu quyết định là hoàn nguyên thay đổi bên ngoài, không cập nhật HCL để chấp nhận nó. Giữ cấu hình mong muốn và tạo normal plan; review hành động Terraform đề xuất để đưa resource về đúng trạng thái. Chỉ apply khi đã xác nhận hành động an toàn và được phê duyệt.

## Khi remote resource đã bị xóa bên ngoài

Nếu một resource đang có trong state nhưng provider không còn tìm thấy đối tượng thật, refresh có thể ghi nhận resource đã mất. Normal plan sau đó thường đề xuất tạo lại resource vì HCL vẫn yêu cầu nó tồn tại.

Ví dụ:

```hcl
resource "aws_s3_bucket" "logs" {
  bucket = "company-production-logs"
}
```

Nếu bucket bị xóa ngoài Terraform, cần xác minh việc xóa có được phê duyệt không và dữ liệu có thể khôi phục không. Nếu bucket cần tồn tại, normal plan có thể đề xuất tạo mới; nhưng tạo bucket mới không khôi phục dữ liệu đã mất và có thể không dùng được cùng tên nếu tên đã được cấp cho tài khoản khác. Nếu việc xóa là quyết định hợp lệ, cần cập nhật HCL và xử lý state theo quy trình phù hợp thay vì để Terraform liên tục đề xuất tạo lại.

Không dùng refresh-only để che giấu việc resource bị xóa. Refresh-only có thể cập nhật state để không còn binding tới remote object đã mất, nhưng nếu resource block vẫn tồn tại, normal plan sẽ đề xuất tạo lại. Chỉ loại bỏ cấu hình hoặc chuyển giao ownership sau khi đã xác định rõ vòng đời mong muốn.

## Khi có tài nguyên mới được tạo ngoài Terraform

Nếu một resource mới được tạo bên ngoài và Terraform chưa có binding trong state, refresh không tự động import nó. Terraform chỉ refresh những resource address đã được quản lý. Nếu muốn Terraform nhận ownership của đối tượng mới, cần khai báo resource block và dùng `import` block hoặc `terraform import` theo quy trình nhập tài nguyên.

Nếu Terraform chỉ cần đọc thông tin tài nguyên do hệ thống khác sở hữu, dùng data source hoặc một kênh công bố output phù hợp. Không import chỉ để làm cho Terraform biết ID; import có nghĩa là đưa đối tượng vào vòng đời quản lý của state đó.

## Phân biệt drift hợp lệ, drift cần sửa và thuộc tính được quản lý bên ngoài

Không phải mọi diff đều cần cùng một hành động. Có thể phân loại như sau:

| Tình huống | Quyết định | Hành động phù hợp |
|---|---|---|
| Thay đổi ngoài Terraform đã được phê duyệt và sẽ duy trì | Chấp nhận làm trạng thái mong muốn mới | Cập nhật HCL, review refresh-only, đồng bộ state và chạy normal plan |
| Thay đổi ngoài Terraform chưa được phê duyệt | Không chấp nhận | Điều tra, giữ HCL và review normal plan để hoàn nguyên |
| Resource bị xóa ngoài Terraform nhưng vẫn cần tồn tại | Cần khôi phục | Kiểm tra backup/dữ liệu và review plan tạo lại hoặc quy trình khôi phục phù hợp |
| Resource mới ngoài Terraform cần Terraform quản lý | Chuyển ownership | Import sau khi xác định owner cũ, backend, địa chỉ và ID |
| Thuộc tính do một hệ thống khác chủ động quản lý | Chia trách nhiệm rõ ràng | Cân nhắc `ignore_changes` đúng thuộc tính và ghi rõ owner bên ngoài |
| Giá trị thay đổi do provider/API chuẩn hóa | Xác minh hành vi provider | Đọc schema/release notes và đánh giá plan, tránh coi mọi diff là thao tác thủ công |

Điểm quan trọng là quyết định phải được ghi nhận. Nếu một thuộc tính được giao cho hệ thống khác quản lý, Terraform cần có cấu hình thể hiện ranh giới đó; nếu không, nhóm vận hành sẽ liên tục gặp diff mà không biết ai chịu trách nhiệm.

## Dùng ignore_changes có giới hạn

`lifecycle.ignore_changes` yêu cầu Terraform bỏ qua thay đổi của một số thuộc tính khi lập kế hoạch cập nhật. Đây là công cụ để mô tả ownership có chủ đích cho thuộc tính được hệ thống khác quản lý; không phải nút tắt drift.

Ví dụ, một hệ thống bên ngoài chịu trách nhiệm gắn tag `LastPatchedBy` sau mỗi lần vá máy. Terraform vẫn quản lý các tag còn lại:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id

  tags = {
    Name        = "orders-api"
    Environment = "production"
  }

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

Ví dụ này chỉ nên dùng nếu quy trình tổ chức đã xác định hệ thống vá máy là owner của tag đó. Cần kiểm tra cú pháp và khả năng tham chiếu thuộc tính theo resource/provider version đang dùng.

Không nên dùng:

```hcl
lifecycle {
  ignore_changes = all
}
```

cho một resource chỉ để loại bỏ các diff khó hiểu. `ignore_changes = all` khiến Terraform bỏ qua thay đổi thuộc tính trong quá trình cập nhật, làm mất khả năng phát hiện nhiều sai lệch quan trọng. Nếu cần giao một thuộc tính cho hệ thống khác, chỉ ignore đúng thuộc tính đó, nêu rõ owner và có quy trình giám sát độc lập.

`ignore_changes` không ngăn Terraform tạo hoặc hủy resource theo mọi trường hợp, không thay thế phân quyền và không đồng bộ state. Nó chỉ thay đổi cách Terraform xử lý các thuộc tính được liệt kê khi lập kế hoạch cập nhật.

## Vì sao không nên dùng refresh=false để xử lý drift?

Tùy chọn `-refresh=false` bỏ qua bước refresh remote objects trước khi Terraform lập kế hoạch. Điều đó có thể làm plan nhanh hơn trong một số tình huống đặc biệt, nhưng plan có thể không phản ánh drift mới nhất.

```bash
terraform plan -refresh=false
```

Không dùng lệnh này như cách làm cho plan sạch hoặc như phương án đồng bộ. Nó không cập nhật state với trạng thái thực tế; ngược lại, nó có thể che khuất thay đổi ngoài Terraform và khiến quyết định apply dựa trên dữ liệu cũ. Nếu cần phát hiện hoặc ghi nhận drift, dùng normal refresh hoặc refresh-only mode.

Nếu một pipeline dùng `-refresh=false` vì lý do hiệu năng hoặc giới hạn API, cần có cơ chế kiểm tra drift riêng, ghi rõ giới hạn dữ liệu và không dùng plan đó làm bằng chứng rằng hạ tầng đang khớp cấu hình.

## Kiểm tra đúng backend, workspace và danh tính provider

Một kết quả plan sai môi trường có thể bị hiểu nhầm là drift hoặc không có drift. Trước khi điều tra, xác nhận phạm vi đang đọc:

```bash
terraform workspace show
terraform workspace list
terraform state list
```

Kiểm tra backend configuration và danh tính provider đang dùng. Với nhiều tài khoản hoặc region, xác minh role, profile, subscription, project và endpoint tương ứng. Không giả định workspace `production` tự động chọn AWS production account; workspace chỉ chọn state theo backend, còn provider identity phải được cấu hình riêng.

Nếu state list rỗng bất thường hoặc plan đề xuất tạo mới toàn bộ resource, dừng lại và kiểm tra backend, key, workspace và credential. Đừng apply để thử kết nối.

## Bảo vệ state và plan khi điều tra drift

State và saved plan có thể chứa giá trị nhạy cảm. Trước khi đồng bộ:

- Dùng state locking của backend để tránh các tiến trình cùng ghi state.
- Sao lưu state nếu quy trình thay đổi quan trọng yêu cầu, ví dụ `terraform state pull` trong vùng lưu trữ được bảo vệ.
- Không commit state, plan file hoặc thư mục `.terraform` vào repository.
- Giới hạn quyền đọc plan artifact và log CI/CD.
- Không in toàn bộ state hoặc output nhạy cảm vào log công khai.
- Ghi lại resource address, thuộc tính drift, nguồn thay đổi, quyết định và người phê duyệt.
- Nếu dùng nhiều workspace, xác minh và backup đúng state của từng workspace.

Ví dụ tạo backup cho workspace hiện tại:

```bash
terraform state pull > state-before-drift-sync.json
```

Lệnh này chỉ đọc state đang được chọn. Nếu có nhiều workspace, cần thực hiện quy trình backup tương ứng cho từng state. Không khôi phục backup cũ bằng cách ghi đè state hiện tại nếu chưa xác định các thay đổi phát sinh sau thời điểm backup.

## Quy trình review trong CI/CD

Một pipeline có thể tách bước phát hiện drift, quyết định chấp nhận và triển khai:

1. **Drift check:** chạy plan với refresh bình thường hoặc refresh-only để thu thập thay đổi.
2. **Phân loại:** tách drift ngoài Terraform khỏi thay đổi do commit HCL mới.
3. **Review:** gắn resource address, thuộc tính, tác nhân và tác động vào yêu cầu thay đổi.
4. **Cập nhật mã:** nếu thay đổi hợp lệ, cập nhật HCL và review source diff.
5. **State sync:** tạo refresh-only plan và yêu cầu phê duyệt trước apply.
6. **Normal plan:** tạo plan mới sau khi state và HCL đã được đồng bộ.
7. **Approval/apply:** chỉ apply saved plan đúng backend/workspace đã được phê duyệt.
8. **Post-check:** kiểm tra state, remote object, output và plan tiếp theo.
9. **Audit:** lưu kết quả, người duyệt, lý do chấp nhận drift và bằng chứng xác minh.

Không nên tự động apply mọi refresh-only plan chỉ vì chúng không sửa resource thật. State cũng là dữ liệu quản lý quan trọng; chấp nhận một trạng thái sai có thể làm các lần plan sau mất khả năng phát hiện thay đổi. Cần phân quyền và review phù hợp với mức độ quan trọng của môi trường.

## Những lỗi thường gặp

**Chạy refresh-only rồi nghĩ HCL đã được cập nhật.** Refresh-only chỉ cập nhật state. HCL vẫn phải được sửa nếu thay đổi ngoài Terraform được chấp nhận làm trạng thái mong muốn mới.

**Cập nhật HCL để làm plan sạch mà chưa xác minh thay đổi.** Việc này có thể hợp thức hóa thao tác trái phép hoặc cấu hình kém an toàn. Xác minh ticket, owner và tác động trước khi đổi source of truth.

**Apply normal plan ngay khi chưa phân loại drift.** Normal plan có thể đề xuất revert, replacement hoặc destroy. Review từng hành động và chỉ apply sau phê duyệt.

**Dùng `-refresh=false` để tránh nhìn thấy diff.** Tùy chọn này bỏ qua refresh và có thể che drift. Không dùng nó làm cách đồng bộ hoặc xác nhận trạng thái.

**Dùng `ignore_changes = all` để loại bỏ cảnh báo.** Cách này che giấu nhiều thuộc tính không còn được Terraform kiểm soát. Chỉ ignore thuộc tính được giao rõ cho hệ thống khác quản lý.

**Nghĩ resource mới ngoài Terraform sẽ tự xuất hiện trong state.** Refresh chỉ cập nhật resource đã được theo dõi. Muốn Terraform quản lý đối tượng mới, cần import; nếu chỉ cần đọc, dùng data source.

**Đồng bộ nhầm workspace hoặc account.** Xác minh backend, workspace, provider identity và region trước khi plan/apply.

**Dùng backup cũ để ghi đè state mới.** Backup có thể không chứa binding hoặc thay đổi hợp lệ phát sinh sau đó. Phân tích lịch sử và chọn quy trình phục hồi có kiểm soát.

## Checklist chấp nhận thay đổi hợp lệ

| Hạng mục | Điều kiện đạt |
|---|---|
| Phạm vi | Đúng backend, workspace, account, region và provider identity |
| Nguồn thay đổi | Có người thực hiện, lý do và bằng chứng/approval |
| Ownership | Đã xác định thuộc tính do Terraform hay hệ thống khác quản lý |
| Quyết định | Rõ giữ thay đổi, hoàn nguyên hay chuyển ownership |
| HCL | Được cập nhật nếu thay đổi sẽ trở thành trạng thái mong muốn mới |
| State | Refresh-only plan được review; backup được bảo vệ khi cần |
| Plan | Normal plan sau đồng bộ không còn thay đổi ngoài dự kiến |
| ignore_changes | Chỉ áp dụng thuộc tính cụ thể, có owner và lý do |
| Security | Không lộ state, credential hoặc plan artifact |
| Audit | Có quyết định, phê duyệt, người thực hiện và kết quả kiểm tra |

## Kết luận

Cập nhật cấu hình để ghi nhận thay đổi hợp lệ cần đồng thời bảo toàn khả năng phát hiện drift. Trước tiên xác minh nguồn thay đổi và owner; nếu quyết định giữ thay đổi, cập nhật HCL để mô tả trạng thái mong muốn mới, dùng refresh-only plan/apply có review để đồng bộ state rồi chạy normal plan để xác nhận không còn sai lệch ngoài dự kiến. Nếu thay đổi chưa được phê duyệt, giữ HCL và điều tra hoặc hoàn nguyên qua plan được duyệt. Chỉ dùng `ignore_changes` cho thuộc tính được giao rõ cho hệ thống khác quản lý; tránh `-refresh=false` và các cách làm sạch plan bằng cách che dữ liệu. Khi backend, workspace, state, HCL và trách nhiệm sở hữu được xác minh, Terraform có thể ghi nhận thay đổi hợp lệ mà vẫn phát hiện được sai lệch cần xử lý.
