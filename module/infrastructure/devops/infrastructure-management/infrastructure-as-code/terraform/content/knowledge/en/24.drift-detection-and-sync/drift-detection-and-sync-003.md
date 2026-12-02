# Phân biệt plan thông thường với plan ở chế độ refresh-only

Terraform quản lý hạ tầng bằng cách đối chiếu cấu hình HCL với thông tin đã lưu trong state và trạng thái thực tế mà provider đọc được từ hệ thống đích. Khi có người thay đổi tài nguyên trực tiếp trên cloud console, CLI của nhà cung cấp hoặc một công cụ khác, trạng thái thực tế có thể lệch khỏi cấu hình và state. Sự khác biệt này thường được gọi là drift.

Khi phát hiện drift, nhóm cần xác định mình muốn Terraform làm gì. Có lúc cần đưa hạ tầng trở lại cấu hình HCL đã được phê duyệt. Có lúc thay đổi ngoài Terraform là có chủ đích và nhóm muốn ghi nhận trạng thái mới vào state trước khi cập nhật cấu hình. Hai mục tiêu này tương ứng với hai chế độ lập kế hoạch khác nhau.

Plan thông thường refresh resource rồi tính toán các hành động cần thiết để đưa hạ tầng về cấu hình mong muốn. Plan ở chế độ refresh-only chỉ lập kế hoạch cập nhật Terraform state và output theo trạng thái thực tế mà provider đọc được; nó không đề xuất thay đổi resource từ xa. Hiểu rõ sự khác biệt giúp nhóm chọn đúng thao tác, tránh vô tình hoàn nguyên một thay đổi khẩn cấp hoặc chấp nhận drift vào state mà không cập nhật HCL.

## 1. Ba trạng thái cần phân biệt

Khi điều tra drift, hãy tách ba nguồn thông tin:

| Thành phần | Vai trò | Câu hỏi cần trả lời |
| --- | --- | --- |
| Cấu hình HCL | Mô tả trạng thái mong muốn | Nhóm muốn tài nguyên có thuộc tính nào? |
| Terraform state | Lưu binding và các thuộc tính đã ghi nhận | Terraform đang liên kết địa chỉ nào với đối tượng nào và đã ghi nhận giá trị gì? |
| Hạ tầng thực tế | Trạng thái hiện tại trên cloud hoặc hệ thống đích | Tài nguyên đang có cấu hình gì ngay lúc này? |

Khi Terraform tạo hoặc quản lý resource, state lưu địa chỉ cấu hình, ID từ provider và các thuộc tính mà provider trả về. Nếu người dùng thay đổi resource bên ngoài Terraform, hạ tầng thực tế thay đổi trước; state có thể vẫn giữ giá trị cũ cho đến khi Terraform refresh và ghi state mới.

Ví dụ, HCL khai báo tag môi trường là `production`, state đang ghi `production`, nhưng một người vận hành đổi tag trực tiếp trên cloud thành `prod`. Lúc này:

- HCL mô tả `production`.
- State có thể vẫn ghi `production`.
- Hạ tầng thực tế đang có `prod`.

Terraform cần refresh để đọc giá trị thực tế, sau đó mới xác định kế hoạch phù hợp với HCL.

## 2. Drift là gì và drift xuất hiện từ đâu?

Drift là sự khác biệt giữa cấu hình mong muốn và trạng thái thực tế của tài nguyên được Terraform quản lý. Drift có thể do:

- Người vận hành thay đổi thuộc tính trực tiếp trên cloud console.
- Một script hoặc hệ thống tự động khác cập nhật tài nguyên.
- Một nhóm khác dùng công cụ riêng để điều chỉnh cùng hạ tầng.
- Nhà cung cấp cloud thay đổi giá trị mặc định hoặc thuộc tính do dịch vụ quản lý.
- Tài nguyên bị xóa, thay thế hoặc sửa đổi ngoài Terraform.
- Quy trình khôi phục sự cố tạo ra cấu hình tạm thời.

Không phải mọi thay đổi quan sát được đều là lỗi. Có thể đó là một ngoại lệ khẩn cấp đã được phê duyệt, một thay đổi cần đưa vào HCL hoặc một thao tác trái quy trình cần hoàn nguyên. Trước khi apply bất kỳ kế hoạch nào, nhóm cần xác định nguồn gốc và ý định của thay đổi.

## 3. Plan thông thường mặc định refresh

Lệnh:

```bash
terraform plan
```

thông thường thực hiện refresh các resource đang được quản lý trước khi so sánh cấu hình với state đã được cập nhật trong quá trình lập kế hoạch. Terraform gọi provider để đọc trạng thái từ xa, rồi tính toán các hành động cần thiết để đưa hạ tầng về trạng thái HCL mô tả.

Vì vậy, plan thông thường có thể phát hiện drift và đồng thời đề xuất cách sửa drift. Ví dụ:

- Nếu tag thực tế khác HCL, plan có thể đề xuất update tag.
- Nếu thuộc tính bị thay đổi yêu cầu thay thế resource, plan có thể đề xuất destroy/create.
- Nếu resource đã bị xóa bên ngoài, plan có thể đề xuất tạo lại vì HCL vẫn khai báo resource đó.
- Nếu giá trị thực tế đã khớp HCL, plan có thể không cần thay đổi resource.

Refresh trong lúc plan không có nghĩa lệnh plan tự ghi state mới vào backend. Plan chỉ tạo kế hoạch và hiển thị thông tin đã đọc được; các thay đổi state được lưu khi kế hoạch được apply thành công.

## 4. Ví dụ plan thông thường xử lý drift

Giả sử HCL khai báo:

```hcl
resource "aws_s3_bucket" "application_logs" {
  bucket = var.logs_bucket_name

  tags = {
    Environment = "production"
    ManagedBy   = "terraform"
  }
}
```

Một người vận hành đổi tag trực tiếp trên AWS:

```text
Environment = "prod"
ManagedBy   = "terraform"
```

Khi chạy:

```bash
terraform plan
```

Terraform refresh bucket, nhận thấy tag thực tế là `prod`, rồi so sánh với HCL đang yêu cầu `production`. Plan thông thường có thể đề xuất cập nhật tag trở lại giá trị trong cấu hình.

Nếu nhóm xác nhận thay đổi ngoài hệ thống là trái quy trình và muốn khôi phục cấu hình chuẩn, đây là hành vi mong muốn. Sau khi review plan, nhóm có thể apply để Terraform sửa hạ tầng từ xa.

## 5. Plan ở chế độ refresh-only làm gì?

Refresh-only là một chế độ lập kế hoạch được hỗ trợ từ Terraform 0.15.4. Nó dùng provider để refresh các resource đang được quản lý, sau đó chỉ đề xuất cập nhật state và output để phản ánh trạng thái thực tế đã đọc được.

Lệnh:

```bash
terraform plan -refresh-only
```

Trong chế độ này:

- Terraform đọc lại thuộc tính hiện tại của các resource mà provider hỗ trợ refresh.
- Plan cho biết state cần thay đổi ra sao để phản ánh những giá trị mới.
- Output có thể thay đổi nếu phụ thuộc vào các thuộc tính đã được refresh.
- Terraform không đề xuất update, create hoặc destroy resource từ xa trong kế hoạch refresh-only.
- Chỉ chạy plan không ghi các thay đổi state vào backend.

Refresh-only hữu ích khi nhóm muốn xem drift đã xảy ra và cân nhắc chấp nhận trạng thái hiện tại vào Terraform state. Đây là bước quan sát và review trước khi ghi nhận state mới.

## 6. Ví dụ refresh-only với cùng thay đổi tag

Tiếp tục ví dụ bucket:

- HCL vẫn yêu cầu tag `Environment = production`.
- Hạ tầng thực tế đang có tag `Environment = prod`.
- State chưa ghi nhận giá trị `prod`.

Chạy:

```bash
terraform plan -refresh-only
```

Terraform đọc tag thực tế và hiển thị rằng state sẽ được cập nhật để ghi nhận `prod`. Kế hoạch này không sửa tag trên AWS về `production`.

Nếu nhóm apply refresh-only, state sẽ phản ánh giá trị `prod`. Tuy nhiên HCL vẫn yêu cầu `production`. Lần plan thông thường tiếp theo sẽ so sánh hai giá trị và có thể đề xuất cập nhật tag trên AWS trở lại `production`.

Đây là điểm quan trọng: refresh-only đồng bộ state với những gì đang có, nhưng không tự biến thay đổi đó thành cấu hình mong muốn lâu dài.

## 7. So sánh hai chế độ

| Tiêu chí | Plan thông thường | Plan refresh-only |
| --- | --- | --- |
| Refresh resource từ provider | Có, mặc định | Có |
| Mục tiêu lập kế hoạch | Đưa hạ tầng về cấu hình HCL | Đưa state/output khớp trạng thái thực tế đã đọc |
| Đề xuất thay đổi resource từ xa | Có thể có create/update/replace/destroy | Không |
| Có thể phát hiện drift | Có | Có |
| Có thể cập nhật state khi apply | Có | Có |
| Chỉ chạy plan có ghi state không? | Không | Không |
| Hữu ích khi | Muốn sửa drift theo cấu hình mong muốn | Muốn xem xét và ghi nhận drift vào state |

Hai chế độ không loại trừ nhau. Trong một quy trình điều tra, nhóm có thể tạo refresh-only plan để hiểu thay đổi thực tế, quyết định cập nhật HCL, rồi tạo plan thông thường để kiểm tra trạng thái cuối cùng.

## 8. Tạo refresh-only plan để review

Để lưu kế hoạch thành file và review trước khi apply:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

Lệnh đầu tiên tạo plan artifact ở chế độ refresh-only. Lệnh thứ hai hiển thị nội dung plan đã lưu để người review xem các thay đổi state/output được đề xuất.

Khi review, hãy kiểm tra:

- Resource nào có thuộc tính thực tế thay đổi?
- Thuộc tính nào sẽ được cập nhật trong state?
- Có resource nào không còn tồn tại trên hệ thống đích?
- Output nào sẽ thay đổi theo dữ liệu refresh?
- Thay đổi có khớp incident/change record hay bằng chứng từ hệ thống đích không?
- Có dấu hiệu thay đổi ngoài dự kiến hoặc không rõ nguồn gốc không?

Plan artifact có thể chứa giá trị nhạy cảm từ state hoặc provider. Cần lưu trữ, truyền tải và xóa file theo chính sách bảo vệ artifact của tổ chức.

## 9. Apply refresh-only để ghi state

Sau khi review và chấp thuận các thay đổi state, có thể apply plan đã lưu:

```bash
terraform apply refresh.tfplan
```

Vì plan file đã chứa chế độ refresh-only, không cần truyền lại cờ refresh-only khi apply file đó. Terraform cập nhật state và output theo kế hoạch đã duyệt; nó không sửa resource từ xa trong chế độ này.

Nếu muốn chạy trực tiếp mà không lưu plan artifact:

```bash
terraform apply -refresh-only
```

Lệnh trực tiếp sẽ tạo kế hoạch refresh-only và yêu cầu xác nhận trước khi ghi state, trừ khi có tùy chọn tự động phê duyệt. Với môi trường quan trọng, nên tách bước plan, review và apply để lưu lại bằng chứng quyết định.

Không dùng `-auto-approve` như cách bỏ qua review drift. Việc cập nhật state có thể ảnh hưởng kế hoạch tiếp theo, đặc biệt khi HCL chưa được điều chỉnh.

## 10. Refresh-only không sửa HCL

Một lỗi hiểu thường gặp là cho rằng apply refresh-only sẽ cập nhật cả file .tf. Terraform không tự sửa cấu hình nguồn. Nó chỉ cập nhật state và output theo dữ liệu provider đọc được.

Sau khi apply refresh-only:

- State có thể đã ghi nhận giá trị mới từ hạ tầng.
- HCL vẫn giữ giá trị mong muốn trước đó.
- Plan thông thường tiếp theo vẫn có thể đề xuất thay đổi hạ tầng để HCL và thực tế khớp nhau.

Nếu nhóm quyết định giữ thay đổi ngoài Terraform, cần cập nhật HCL bằng pull request, review và kiểm tra plan. Nếu nhóm muốn hoàn nguyên thay đổi, giữ HCL như cấu hình chuẩn và dùng plan thông thường để xem Terraform sẽ sửa tài nguyên thế nào.

Không nên cập nhật HCL chỉ để làm cho plan hết drift nếu chưa có quyết định rằng thay đổi đó là trạng thái mong muốn được phê duyệt.

## 11. Khi nào nên dùng plan thông thường?

Chọn plan thông thường khi mục tiêu là kiểm tra các hành động cần thiết để đạt trạng thái HCL mong muốn.

Các tình huống thường gặp:

- Một người đã thay đổi cấu hình ngoài Terraform và nhóm muốn hoàn nguyên.
- HCL được cập nhật qua pull request và nhóm muốn triển khai trạng thái mới.
- Một resource bị xóa ngoài ý muốn và cần được tạo lại.
- Nhóm cần biết thay đổi drift có gây update tại chỗ hay replace resource.
- Nhóm muốn kiểm tra tổng thể các thay đổi dự kiến trước khi apply.

Plan thông thường phù hợp cho quyết định “hạ tầng cần trở về trạng thái nào theo cấu hình đã duyệt?”. Nó không có nghĩa mọi thay đổi được đề xuất đều an toàn; vẫn phải review các hành động create, update, replace và destroy.

## 12. Khi nào nên dùng refresh-only?

Chọn refresh-only khi mục tiêu là quan sát hoặc chấp nhận trạng thái thực tế vào state, thường sau khi nhóm đã xác định thay đổi ngoài Terraform là có chủ đích hoặc cần ghi nhận trước khi quyết định cập nhật HCL.

Ví dụ:

- Một thay đổi khẩn cấp đã được incident commander phê duyệt và cần ghi nhận vào state.
- Nhóm đang điều tra drift và muốn xem state sẽ thay đổi thế nào trước khi quyết định giữ hay hoàn nguyên.
- Một thuộc tính được điều chỉnh trực tiếp trên cloud và nhóm đã xác nhận trạng thái hiện tại là đúng.
- Một resource bị xóa ngoài hệ thống và nhóm cần phản ánh sự vắng mặt của nó trong state trước khi cập nhật cấu hình.
- Một output phụ thuộc vào thuộc tính remote đã thay đổi và cần được refresh.

Refresh-only là thao tác thay đổi state khi apply, nên vẫn cần review. Nó không phải lệnh kiểm tra vô hại nếu nhóm áp dụng kết quả mà chưa hiểu ảnh hưởng tới plan tiếp theo.

## 13. Resource bị xóa ngoài Terraform

Giả sử HCL vẫn khai báo một database, nhưng người vận hành đã xóa database trực tiếp trên cloud.

Plan thông thường refresh và nhận ra resource không còn tồn tại. Vì HCL vẫn mô tả database, Terraform có thể đề xuất tạo lại resource.

Plan refresh-only có thể đề xuất loại binding tương ứng khỏi state vì provider xác nhận resource đã biến mất. Sau khi apply refresh-only:

- State không còn ghi resource như một đối tượng đang được quản lý.
- HCL vẫn có resource block.
- Plan thông thường tiếp theo có thể đề xuất tạo lại database.

Nếu việc xóa là ngoài ý muốn, nhóm có thể review kế hoạch khôi phục. Nếu việc xóa là chủ đích, cần cập nhật HCL hoặc quyết định quản lý phù hợp trước khi chạy plan thông thường. Với tài nguyên chứa dữ liệu, phải đánh giá backup và khả năng phục hồi trước khi cho phép tạo mới hoặc thay thế.

## 14. Output và data source trong refresh

Refresh không chỉ liên quan đến các thuộc tính resource. Các output phụ thuộc vào resource có thể thay đổi khi provider đọc được giá trị mới. Data source cũng được đọc lại trong quá trình plan theo dependency và hành vi của cấu hình.

Ví dụ:

```hcl
output "database_endpoint" {
  description = "Endpoint của database"
  value       = aws_db_instance.main.address
}
```

Nếu endpoint thực tế thay đổi do một thao tác ngoài Terraform hoặc do dịch vụ thay đổi địa chỉ, refresh-only plan có thể cho thấy output thay đổi theo state mới. Nó không sửa cấu hình resource hoặc đổi endpoint trên cloud.

Khi output được dùng bởi hệ thống downstream, hãy xác định ai tiêu thụ output và liệu việc cập nhật state có ảnh hưởng tới quy trình triển khai khác hay không. Output có thể nhạy cảm; tuân thủ chính sách bảo vệ state và plan.

## 15. Phân biệt refresh-only với -refresh=false

Hai tùy chọn này có ý nghĩa khác nhau:

| Tùy chọn | Hành vi |
| --- | --- |
| `-refresh-only` | Vẫn refresh provider và chỉ lập kế hoạch cập nhật state/output |
| `-refresh=false` | Bỏ qua bước refresh trong plan thông thường, sử dụng thông tin state hiện có để lập kế hoạch |

Ví dụ:

```bash
terraform plan -refresh=false
```

Lệnh này không phải cách chấp nhận drift. Vì Terraform không đọc trạng thái mới từ provider, plan có thể dựa trên thông tin cũ và bỏ sót những thay đổi ngoài hệ thống. Nó có thể hữu ích trong một số tình huống đặc biệt cần giảm thời gian refresh, nhưng không phù hợp để điều tra drift hoặc làm quy trình triển khai thường lệ.

Không nhầm -refresh=false với refresh-only. Một tùy chọn bỏ qua refresh; tùy chọn còn lại refresh nhưng giới hạn kế hoạch vào state/output.

## 16. Lưu ý về lệnh terraform refresh cũ

Các phiên bản Terraform trước đây có lệnh:

```bash
terraform refresh
```

Lệnh này đã bị deprecated. Nó có thể cập nhật state trực tiếp theo trạng thái thực tế mà không tạo bước review plan rõ ràng như quy trình hiện đại.

Nên dùng:

```bash
terraform plan -refresh-only
terraform apply -refresh-only
```

Quy trình hai bước cho phép nhóm xem trước các thay đổi state, xác nhận nguồn gốc drift và phê duyệt trước khi ghi nhận. Không nên dùng lệnh cũ trong tài liệu hoặc pipeline mới.

## 17. Giới hạn của việc phát hiện drift

Terraform chỉ có thể refresh những thuộc tính và đối tượng mà provider có khả năng đọc qua API. Vì vậy:

- Một số thuộc tính có thể không được provider đọc lại đầy đủ.
- API của cloud có thể trả dữ liệu chậm hoặc eventual consistency sau thao tác gần nhất.
- Quyền IAM thiếu có thể làm refresh thất bại hoặc không đọc được resource.
- Provider version khác nhau có thể đọc hoặc chuẩn hóa thuộc tính khác nhau.
- Một số thay đổi nội bộ của dịch vụ không được biểu diễn thành thuộc tính Terraform.
- Data source và computed attribute có thể thay đổi theo thời gian mà không phải là cấu hình do người dùng sửa.

Plan không có drift không chứng minh mọi khía cạnh của hạ tầng hoàn toàn giống HCL. Nó chỉ cho biết Terraform không phát hiện thay đổi cần xử lý qua những thông tin provider trả về trong lần refresh đó.

Khi kết quả refresh bất thường, kiểm tra credential, provider version, quyền API, log audit và trạng thái dịch vụ trước khi apply.

## 18. Ảnh hưởng của lifecycle ignore_changes

Một resource có thể dùng `lifecycle.ignore_changes` để Terraform bỏ qua thay đổi của một số thuộc tính khi lập kế hoạch cập nhật resource. Ví dụ:

```hcl
resource "aws_instance" "application" {
  ami           = var.ami_id
  instance_type = var.instance_type

  lifecycle {
    ignore_changes = [tags["LastPatchedBy"]]
  }
}
```

Thiết lập này có thể phù hợp với thuộc tính do một hệ thống khác quản lý theo thỏa thuận rõ ràng. Tuy nhiên, nó không phải cơ chế đồng bộ drift tổng quát và không thay thế quyết định về nguồn sở hữu cấu hình.

Trước khi dùng `ignore_changes`, cần xác định:

- Hệ thống nào là chủ sở hữu của thuộc tính bị bỏ qua?
- Vì sao thuộc tính đó không được quản lý bởi HCL?
- Có rủi ro bảo mật hoặc vận hành nếu giá trị thay đổi không?
- Ai chịu trách nhiệm kiểm tra và khôi phục giá trị?

Không thêm ignore_changes chỉ để làm plan biến mất cảnh báo drift. Cần giữ hợp đồng ownership rõ ràng giữa Terraform và công cụ bên ngoài.

## 19. Quy trình điều tra và đồng bộ drift an toàn

Một quy trình thực tế có thể gồm:

1. Xác định root module, workspace và backend đang quản lý tài nguyên.
2. Xác định incident/change record hoặc nguồn thay đổi ngoài Terraform.
3. Kiểm tra tiến trình Terraform khác đang chạy và phối hợp với nhóm sở hữu state.
4. Chạy plan thông thường để quan sát drift và hành động Terraform muốn thực hiện.
5. Nếu cần tách việc ghi nhận state khỏi việc sửa hạ tầng, tạo refresh-only plan.
6. Review mọi resource, thuộc tính, output và resource đã biến mất.
7. Quyết định giữ thay đổi, hoàn nguyên hay thay bằng giải pháp khác.
8. Nếu giữ, cập nhật HCL qua pull request; nếu hoàn nguyên, giữ cấu hình chuẩn.
9. Apply refresh-only khi nhóm chấp thuận cập nhật state, hoặc apply plan thông thường khi nhóm chấp thuận thay đổi hạ tầng.
10. Chạy plan thông thường sau khi HCL/state đã được đồng bộ để xác nhận trạng thái cuối.
11. Ghi lại kết quả và đóng ngoại lệ hoặc incident.

Trong môi trường quan trọng, tạo backup state theo quy trình backend trước khi ghi state. Không tải state hoặc plan chứa dữ liệu nhạy cảm về nơi lưu trữ không được bảo vệ.

## 20. Ví dụ luồng quyết định

```mermaid
flowchart TD
  A[Phát hiện thay đổi ngoài Terraform] --> B[Chạy plan để quan sát drift]
  B --> C{Thay đổi có được chấp thuận giữ lại?}
  C -->|Không| D[Giữ HCL đã duyệt]
  D --> E[Review plan thông thường]
  E --> F[Apply để sửa hạ tầng]
  C -->|Có| G[Tạo refresh-only plan]
  G --> H[Review thay đổi state và output]
  H --> I[Apply refresh-only]
  I --> J[Cập nhật HCL qua pull request]
  J --> K[Chạy plan thông thường]
  K --> L[Review và triển khai phần thay đổi còn lại]
  F --> M[Kiểm tra state và dịch vụ]
  L --> M
```

Sơ đồ mô tả hai hướng xử lý phổ biến. Trong thực tế, nhóm có thể cần cập nhật HCL trước hoặc sau khi ghi state tùy mức độ khẩn cấp và chính sách kiểm soát thay đổi. Điểm quan trọng là phải review cả thay đổi state lẫn thay đổi hạ tầng.

## 21. Dùng plan file trong CI/CD

Trong pipeline, nên tách rõ bước lập kế hoạch và bước áp dụng. Ví dụ tạo plan thông thường:

```bash
terraform plan -out=normal.tfplan
terraform show normal.tfplan
```

Hoặc tạo refresh-only plan trong job điều tra drift:

```bash
terraform plan -refresh-only -out=refresh.tfplan
terraform show refresh.tfplan
```

Sau review và phê duyệt, job apply dùng đúng plan artifact đã được tạo:

```bash
terraform apply refresh.tfplan
```

Không tạo lại plan ở một commit hoặc trạng thái khác rồi apply mà không review lại. Plan file gắn với cấu hình, state snapshot và dependency tại thời điểm tạo; nếu state đã thay đổi hoặc môi trường có thay đổi mới, cần tạo plan mới.

Plan file có thể chứa dữ liệu nhạy cảm. CI cần bảo vệ artifact bằng quyền truy cập, thời hạn lưu và cơ chế truyền tải phù hợp. Không ghi nội dung state hoặc plan đầy đủ vào log công khai.

## 22. State locking và phối hợp nhóm

Refresh-only apply vẫn là thao tác ghi state. Khi backend hỗ trợ state locking, Terraform dùng lock để tránh nhiều tiến trình Terraform đồng thời ghi cùng state.

Tuy nhiên, state lock không ngăn người dùng thay đổi resource trực tiếp trên cloud console. Vì vậy:

- Phối hợp với người đang xử lý incident trước khi refresh/apply.
- Tránh chạy nhiều apply đồng thời trên cùng state.
- Không dùng `-lock=false` chỉ để vượt qua lock conflict.
- Không dùng `force-unlock` nếu chưa xác minh tiến trình giữ lock đã kết thúc.
- Nếu hạ tầng tiếp tục thay đổi trong lúc điều tra, tạo plan mới sau khi xác nhận trạng thái đã ổn định.

Khi có nhiều workspace, mỗi workspace thường có state riêng. Cần chạy quy trình drift trên đúng workspace và xác nhận không nhầm môi trường.

## 23. Những sai lầm thường gặp

**"Plan thông thường không refresh."** Không đúng. Plan thông thường mặc định refresh resource trước khi tính toán thay đổi.

**"Refresh-only sẽ sửa resource trên cloud."** Không đúng. Nó chỉ lập kế hoạch cập nhật state và output theo dữ liệu provider đọc được.

**"Apply refresh-only sẽ cập nhật file HCL."** Không đúng. HCL là mã nguồn; nhóm phải cập nhật bằng thay đổi được review.

**"Chạy plan đã ghi state mới."** Không đúng. Plan chỉ tạo kế hoạch; state được cập nhật khi apply thành công.

**"Refresh-only đã chấp nhận drift thì plan thông thường sẽ không còn thay đổi."** Không nhất thiết. Nếu HCL vẫn yêu cầu giá trị khác, plan thông thường có thể đề xuất hoàn nguyên.

**"Refresh-only và -refresh=false là một."** Không đúng. Refresh-only vẫn đọc provider; -refresh=false bỏ qua refresh.

**"Không có drift trong plan nghĩa là hạ tầng chắc chắn khớp hoàn toàn."** Không đúng. Kết quả phụ thuộc khả năng đọc của provider và thuộc tính được quản lý.

**"Có thể dùng ignore_changes để xử lý mọi drift."** Không đúng. Chỉ dùng khi ownership của thuộc tính được xác định và việc bỏ qua có chủ đích.

**"Lệnh terraform refresh cũ là lựa chọn tốt cho pipeline mới."** Không đúng. Dùng plan/apply ở chế độ refresh-only để có bước review rõ ràng.

## 24. Checklist trước khi apply refresh-only

- [ ] Đã xác nhận đúng root module, workspace và backend.
- [ ] Đã xác định nguồn gốc thay đổi ngoài Terraform.
- [ ] Đã xác nhận người sở hữu tài nguyên và state.
- [ ] Đã kiểm tra không có tiến trình apply xung đột.
- [ ] Đã tạo refresh-only plan và đọc toàn bộ thay đổi state/output.
- [ ] Đã xác minh resource bị thay đổi hoặc bị xóa.
- [ ] Đã xác định thay đổi có được chấp thuận giữ lại hay cần hoàn nguyên.
- [ ] Đã đánh giá tác động tới HCL và plan thông thường tiếp theo.
- [ ] Đã backup state theo chính sách khi cần.
- [ ] Plan artifact được bảo vệ như dữ liệu nhạy cảm.
- [ ] Apply đúng plan đã review.
- [ ] Đã chạy plan thông thường sau đồng bộ và xác nhận hành động còn lại.

## 25. Tự kiểm tra mức độ hiểu bài

1. Plan thông thường refresh những gì trước khi tính toán kế hoạch?
2. Refresh-only plan khác plan thông thường ở mục tiêu và loại hành động được đề xuất như thế nào?
3. Vì sao chạy plan không tự ghi state mới vào backend?
4. Khi nào nên apply refresh-only để ghi nhận drift?
5. Vì sao apply refresh-only không cập nhật file HCL?
6. Nếu một resource bị xóa trực tiếp trên cloud, hai chế độ plan có thể đề xuất kết quả khác nhau thế nào?
7. -refresh=false khác -refresh-only ở đâu?
8. Vì sao cần chạy plan thông thường sau khi chấp nhận drift vào state?
9. State lock bảo vệ điều gì và không bảo vệ điều gì?
10. Những giới hạn nào của provider có thể khiến Terraform không phát hiện được mọi thay đổi thực tế?

Khi trả lời được các câu hỏi này, người học có thể chọn đúng chế độ plan để điều tra drift, phân biệt việc ghi nhận trạng thái thực tế với việc sửa hạ tầng, review tác động tới state và đưa cấu hình trở lại quy trình quản lý có kiểm soát.
