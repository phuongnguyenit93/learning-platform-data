# Hiểu mục đích và giới hạn của -target trong xử lý tình huống đặc biệt

## 1. Vì sao Terraform có tùy chọn -target?

Terraform thường lập kế hoạch cho toàn bộ root module. Khi chạy `terraform plan`, Terraform đọc cấu hình, state và thông tin từ provider, sau đó xác định các thay đổi cần thiết trên toàn bộ phạm vi được quản lý. Cách làm này giúp người vận hành nhìn thấy tác động tổng thể trước khi áp dụng.

Tuy nhiên, đôi khi một tình huống đặc biệt yêu cầu tập trung vào một phần hạ tầng. Ví dụ:

- Một resource cần được tạo trước để cung cấp ID cho phần cấu hình còn lại.
- Một thao tác khôi phục cần xử lý một đối tượng cụ thể sau khi có sự cố.
- Một thay đổi tạm thời cần được thực hiện để xử lý giới hạn hoặc lỗi trong quy trình triển khai.
- Một resource cần được đưa vào state hoặc cập nhật trước khi tiếp tục quy trình thông thường.

Terraform cung cấp tùy chọn dòng lệnh `-target` để yêu cầu plan hoặc apply tập trung vào một địa chỉ resource hay module cụ thể cùng các dependency cần thiết của nó.

`-target` là công cụ hỗ trợ xử lý tình huống đặc biệt. Nó giúp giới hạn phạm vi một lần lập kế hoạch, nhưng không thay thế quy trình quản lý hạ tầng bình thường. Dùng target thường xuyên có thể khiến nhóm bỏ sót những thay đổi khác trong cấu hình, làm trạng thái triển khai khó theo dõi và che khuất vấn đề cần được xử lý ở cấp thiết kế.

## 2. Cú pháp cơ bản

Tùy chọn `-target` nhận một resource address hoặc module address:

```bash
terraform plan -target=aws_instance.app
```

Lệnh trên yêu cầu Terraform lập kế hoạch cho resource `aws_instance.app` và các dependency cần thiết để xử lý resource đó.

Có thể dùng target khi apply:

```bash
terraform apply -target=aws_instance.app
```

Terraform sẽ lập kế hoạch và thực hiện phạm vi được chọn cùng các dependency cần thiết. Trong quy trình an toàn, nên chạy plan có target trước, xem xét kết quả rồi mới quyết định apply.

Có thể chỉ định nhiều target bằng cách lặp lại tùy chọn:

```bash
terraform plan \
  -target=aws_vpc.main \
  -target=aws_subnet.app
```

Mỗi target bổ sung một địa chỉ vào phạm vi được chọn. Terraform vẫn phân tích dependency graph để đưa vào những đối tượng cần thiết cho các target đó.

### Target không phải tên argument trong HCL

`-target` là tùy chọn của Terraform CLI, được truyền khi chạy lệnh. Không khai báo nó trong block `terraform`, `resource` hoặc `module`.

Ví dụ không hợp lệ:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.micro"

  target = true
}
```

Muốn dùng target, hãy truyền địa chỉ qua dòng lệnh:

```bash
terraform plan -target=aws_instance.app
```

Cấu hình HCL vẫn mô tả trạng thái mong muốn. Target chỉ điều chỉnh phạm vi của một lần chạy CLI; nó không thay đổi định nghĩa resource hoặc biến cấu hình.

## 3. Resource address dùng với -target

Để chọn đúng đối tượng, cần hiểu cách viết resource address. Địa chỉ của một resource thường có dạng:

```text
<resource_type>.<resource_name>
```

Ví dụ:

```text
aws_vpc.main
aws_subnet.private
aws_instance.app
```

Nếu resource dùng `count`, có thể chỉ định instance bằng chỉ số:

```text
aws_instance.worker[0]
```

Nếu resource dùng `for_each`, có thể chỉ định instance bằng khóa:

```text
aws_instance.service["api"]
```

Ví dụ lệnh:

```bash
terraform plan -target='aws_instance.service["api"]'
```

Khi làm việc trong PowerShell hoặc shell khác, cần đặt dấu nháy phù hợp để shell truyền nguyên địa chỉ có dấu ngoặc vuông và dấu ngoặc kép đến Terraform. Nếu địa chỉ bị shell diễn giải sai, Terraform có thể báo lỗi cú pháp hoặc không tìm thấy đối tượng.

### Target module

Có thể target một module để chọn các resource thuộc module đó:

```bash
terraform plan -target=module.network
```

Nếu module được gọi lồng nhau, địa chỉ có thể bao gồm nhiều thành phần module:

```text
module.platform.module.network
```

Nếu module dùng `for_each` hoặc `count`, địa chỉ module instance có thể có khóa hoặc chỉ số, ví dụ:

```text
module.application["api"]
module.worker[0]
```

Khi target module, Terraform xem các resource trong phạm vi module được chọn và các dependency cần thiết của chúng. Hãy kiểm tra plan để xác nhận phạm vi thực tế, nhất là khi module có nhiều resource hoặc module con.

## 4. Terraform đưa những gì vào targeted plan?

Khi chọn một resource làm target, Terraform không chỉ chạy riêng resource đó trong cô lập. Terraform cần đưa vào kế hoạch các dependency mà target tham chiếu hoặc cần để có thể thực hiện thao tác.

Ví dụ:

```hcl
resource "aws_vpc" "main" {
  cidr_block = "10.130.0.0/16"
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = "10.130.1.0/24"
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = "t3.micro"
  subnet_id     = aws_subnet.app.id
}
```

Nếu target máy ảo:

```bash
terraform plan -target=aws_instance.app
```

Terraform cần VPC và subnet để tạo máy ảo, nên các dependency này có thể được đưa vào targeted plan. Quan hệ dữ liệu là:

```mermaid
flowchart TD
    VPC["aws_vpc.main"] --> SUBNET["aws_subnet.app"]
    SUBNET --> EC2["aws_instance.app (target)"]
```

Target không có nghĩa là chỉ một resource duy nhất sẽ thay đổi. Những dependency cần thiết có thể cũng được tạo hoặc cập nhật để target có thể được xử lý đúng.

Ngược lại, các resource độc lập hoặc các resource chỉ phụ thuộc vào target thường không tự động được đưa vào chỉ vì chúng nằm trong cùng root module. Vì vậy, targeted plan có thể không thể hiện đầy đủ mọi thay đổi đang chờ trong cấu hình.

## 5. Dependency graph vẫn có hiệu lực

Tùy chọn `-target` không tắt dependency graph. Terraform vẫn phân tích quan hệ giữa các đối tượng và tuân thủ thứ tự cần thiết trong phạm vi được chọn.

Ví dụ, nếu một resource cần VPC ID, Terraform vẫn phải xử lý VPC trước resource đó. Nếu dependency chưa có trong state và cần tạo mới, dependency có thể được đưa vào targeted plan.

Điều này giúp target không phải một cách bỏ qua các điều kiện dữ liệu của resource. Nó chọn điểm tập trung, còn Terraform tiếp tục sử dụng graph để xác định các thành phần cần thiết.

Tuy nhiên, target không tự động bao gồm toàn bộ hệ thống liên quan về mặt nghiệp vụ. Một ứng dụng có thể cần database, DNS, secrets hoặc policy để hoạt động, nhưng nếu những quan hệ này không được biểu diễn bằng tham chiếu hay dependency trong cấu hình, Terraform không thể suy ra tất cả chỉ từ việc target resource ứng dụng.

Do đó:

- Dùng tham chiếu thuộc tính để thể hiện dependency thực sự.
- Dùng `depends_on` cho quan hệ ẩn không thể biểu diễn bằng dữ liệu.
- Không xem targeted plan là kiểm tra readiness của ứng dụng.
- Review các thành phần ngoài phạm vi target có thể cần thay đổi tiếp theo.

## 6. Khi nào nên dùng -target?

Terraform khuyến nghị dùng `-target` trong các tình huống đặc biệt, không phải quy trình triển khai thường ngày. Một số trường hợp có thể cân nhắc:

### Khôi phục sau sự cố

Một resource quan trọng có thể cần được xử lý trước để khôi phục một phần hạ tầng. Target giúp tập trung kế hoạch vào đối tượng đó và dependency của nó.

Ví dụ, nhóm cần tạo lại một VPC trước khi tiếp tục xử lý các resource phụ thuộc. Có thể dùng target để tập trung vào VPC, nhưng phải xem xét kỹ những resource nào bị ảnh hưởng và chạy full plan sau khi xử lý.

### Xử lý giới hạn tạm thời của quy trình triển khai

Một thay đổi có thể bị chặn bởi một giới hạn tạm thời trong quy trình hoặc công cụ tự động hóa. Target có thể giúp thực hiện một phần thay đổi có kiểm soát trong lúc nhóm chuẩn bị sửa quy trình tổng thể.

Cách xử lý này nên có lý do, người chịu trách nhiệm và bước kết thúc rõ ràng. Nếu cùng một loại target được sử dụng lặp đi lặp lại, đó có thể là dấu hiệu cấu hình hoặc quy trình module cần được thiết kế lại.

### Thực hiện một bước chuẩn bị đặc biệt

Trong một số tình huống, một resource nền tảng cần được tạo trước để các phần cấu hình còn lại có thể tiếp tục. Target có thể hỗ trợ bước chuẩn bị đó nếu dependency graph và cấu hình hiện tại đã được hiểu rõ.

Ví dụ, một nhóm cần tạo một resource nền tảng rồi dùng output của nó trong bước triển khai tiếp theo. Hãy kiểm tra rằng bước tiếp theo sẽ chạy full plan để phát hiện mọi thay đổi còn lại.

### Xử lý trạng thái không đồng bộ

Sau một sự cố hoặc thao tác thủ công, state và hạ tầng thực tế có thể cần được kiểm tra hoặc điều chỉnh. Target có thể hỗ trợ tập trung vào resource liên quan, nhưng không thay thế quy trình import, state management hoặc refresh khi các quy trình đó mới là cách xử lý đúng.

Không nên dùng target để che giấu một state bị sai hoặc để tránh điều tra nguyên nhân gốc.

## 7. Những giới hạn và rủi ro của -target

Targeted plan chỉ bao phủ một phần dependency graph. Vì vậy, nó có thể không thể hiện đầy đủ tác động của toàn bộ cấu hình.

### Có thể bỏ sót thay đổi khác

Giả sử cấu hình có ba resource độc lập: VPC, database và bucket. Nếu chỉ target VPC, các thay đổi đang chờ ở database hoặc bucket có thể không xuất hiện trong targeted plan.

Nếu nhóm apply targeted plan rồi kết luận toàn bộ cấu hình đã đồng bộ, những thay đổi bị bỏ qua có thể tồn tại mà không được xử lý.

### Có thể tạo trạng thái trung gian

Một lần apply có target có thể đưa một phần hạ tầng đến trạng thái mới trong khi các phần khác vẫn ở trạng thái cũ. Trạng thái này có thể chỉ là bước chuyển tiếp, nhưng cần biết rõ và có kế hoạch hoàn tất.

Ví dụ, một resource mới được tạo nhưng DNS hoặc policy liên quan chưa được cập nhật. Hạ tầng có thể tồn tại nhưng ứng dụng chưa hoạt động như mong muốn.

### Có thể che khuất vấn đề thiết kế

Nếu thường xuyên phải target từng resource để triển khai, cấu hình có thể thiếu dependency, module có giao diện chưa rõ hoặc quy trình triển khai không được thiết kế tốt.

Target không giải quyết nguyên nhân đó. Cần xem lại cấu hình, dependency graph và cách chia module để quy trình thông thường có thể lập kế hoạch đầy đủ.

### Không thay thế kiểm tra plan

Một targeted plan vẫn cần được review. Nó có thể chứa thao tác tạo, cập nhật, thay thế hoặc xóa resource trong phạm vi được chọn và các dependency. Không được giả định rằng target luôn chỉ tạo một resource hoặc luôn an toàn.

### Có thể làm nhóm hiểu sai trạng thái tổng thể

Nếu một pipeline chỉ lưu targeted plan, báo cáo triển khai có thể không phản ánh những thay đổi còn lại trong root module. Nhóm cần ghi rõ đây là một thao tác targeted, lý do sử dụng và kết quả của full plan tiếp theo.

## 8. Ví dụ: targeted plan và full plan khác nhau

Giả sử cấu hình có ba nhóm resource:

```hcl
resource "aws_vpc" "main" {
  cidr_block = var.vpc_cidr
}

resource "aws_s3_bucket" "logs" {
  bucket = var.logs_bucket_name
}

resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = aws_subnet.app.id
}

resource "aws_subnet" "app" {
  vpc_id     = aws_vpc.main.id
  cidr_block = var.subnet_cidr
}
```

Nếu chỉ chạy:

```bash
terraform plan -target=aws_instance.app
```

Terraform tập trung vào máy ảo và dependency cần thiết như subnet, VPC. Thay đổi độc lập ở bucket log có thể không xuất hiện trong kế hoạch này.

Khi chạy full plan:

```bash
terraform plan
```

Terraform đánh giá toàn bộ cấu hình trong root module và có thể phát hiện thêm thay đổi của bucket log hoặc các resource độc lập khác.

Sơ đồ phạm vi khái niệm:

```mermaid
flowchart TD
    VPC["VPC"] --> SUBNET["Subnet"]
    SUBNET --> APP["Instance (target)"]
    LOGS["Logs bucket (độc lập)"]

    style APP stroke-width:3px
```

Targeted plan tập trung vào nhánh cần thiết cho instance; full plan xem xét cả bucket log. Vì vậy, targeted plan không thể được dùng thay cho full plan cuối cùng.

## 9. Quy trình sử dụng target có kiểm soát

Khi thật sự cần target, hãy sử dụng một quy trình có điểm bắt đầu, lý do và bước kết thúc rõ ràng.

1. **Xác định sự cố hoặc mục tiêu đặc biệt.** Ghi rõ vì sao full plan/apply thông thường chưa phù hợp.
2. **Xác định địa chỉ chính xác.** Dùng resource address hoặc module address; kiểm tra khóa `for_each` và chỉ số `count` nếu có.
3. **Kiểm tra workspace và backend.** Bảo đảm đang thao tác đúng môi trường và state.
4. **Chạy targeted plan.** Dùng `terraform plan -target=...` và lưu plan nếu quy trình yêu cầu.
5. **Review toàn bộ targeted plan.** Kiểm tra dependency được đưa vào, các thao tác create/update/delete/replace và giá trị unknown.
6. **Apply theo kế hoạch đã review.** Chỉ thực hiện khi phạm vi và tác động được chấp thuận.
7. **Chạy full plan ngay sau đó.** Dùng `terraform plan` không có `-target` để phát hiện những thay đổi còn lại.
8. **Hoàn tất các thay đổi còn lại.** Review và apply theo quy trình triển khai bình thường.
9. **Ghi lại lý do và kết quả.** Nêu rõ vì sao target được dùng, resource nào đã được chọn và full plan sau đó còn gì.

Nếu đã lưu targeted plan vào tệp:

```bash
terraform plan \
  -target=aws_instance.app \
  -out=targeted.tfplan
```

Sau khi review, có thể áp dụng đúng kế hoạch đã lưu:

```bash
terraform apply targeted.tfplan
```

Khi apply một saved plan, Terraform thực hiện kế hoạch đã lưu; không cần truyền lại `-target`. Bảo vệ file plan vì nó có thể chứa dữ liệu nhạy cảm và thông tin hạ tầng.

Sau khi targeted apply hoàn tất, chạy:

```bash
terraform plan
```

Full plan này là bước quan trọng để xem những thay đổi nào vẫn còn ngoài lần targeted apply. Nếu còn thay đổi, hãy phân tích và xử lý theo quy trình thông thường.

## 10. Lưu ý với module, count và for_each

Target phải dùng địa chỉ phù hợp với cấu trúc cấu hình hiện tại. Với resource đơn lẻ:

```bash
terraform plan -target=aws_instance.app
```

Với resource có `count`:

```bash
terraform plan -target='aws_instance.worker[0]'
```

Với resource có `for_each`:

```bash
terraform plan -target='aws_instance.service["api"]'
```

Với module:

```bash
terraform plan -target=module.network
```

Với resource bên trong module:

```bash
terraform plan -target=module.network.aws_vpc.main
```

Với module lồng nhau, địa chỉ có thể chứa nhiều phần `module.<name>`. Nếu module hoặc resource dùng `for_each`, địa chỉ có thể cần khóa instance tương ứng.

Khi target một instance cụ thể, hãy chắc chắn khóa hoặc chỉ số vẫn đúng với cấu hình và state hiện tại. Nếu địa chỉ sai, Terraform có thể báo không tìm thấy target hoặc phạm vi kế hoạch không như dự định.

## 11. -target không thay thế các lệnh và quy trình khác

Một số vấn đề không nên xử lý bằng target:

| Nhu cầu | Cách xử lý phù hợp |
|---|---|
| Kiểm tra toàn bộ thay đổi dự kiến | `terraform plan` không có target |
| Đưa resource hiện có vào state | Quy trình `terraform import` hoặc import block phù hợp |
| Di chuyển địa chỉ resource trong state | `moved` block hoặc `terraform state mv` có kiểm soát |
| Sửa cấu hình thiếu dependency | Bổ sung tham chiếu thuộc tính hoặc `depends_on` đúng phạm vi |
| Kiểm tra sai lệch ngoài cấu hình | Refresh/plan và quy trình xử lý drift |
| Khôi phục state | Quy trình backup và phục hồi backend/state |
| Triển khai định kỳ | Quy trình plan/apply toàn bộ cấu hình |

Target không phải bộ lọc để thay thế module design, không phải công cụ sửa state và không phải phương thức triển khai mặc định cho CI/CD.

Nếu một resource không được quản lý đúng, cần xác định đó là vấn đề cấu hình, dependency, state hay provider. Chọn công cụ đúng nguyên nhân sẽ giúp tránh tạo thêm trạng thái trung gian khó giải thích.

## 12. Tương tác với state locking và saved plan

Target không làm mất yêu cầu quản lý state an toàn. Khi Terraform thực hiện plan/apply với backend hỗ trợ locking, vẫn cần tuân thủ cơ chế khóa state để tránh các thao tác đồng thời gây xung đột.

Một targeted apply vẫn cập nhật state của các resource đã được xử lý. Vì vậy:

- Không chạy nhiều thao tác thay đổi state đồng thời trên cùng workspace.
- Xác minh đúng backend và workspace trước khi chạy.
- Giữ file saved plan an toàn nếu có lưu.
- Không sửa trực tiếp state chỉ vì targeted plan không bao phủ resource mong muốn.
- Sau thao tác, chạy full plan để đánh giá trạng thái tổng thể.

Saved plan thể hiện kế hoạch được tạo tại một thời điểm. Nếu state hoặc cấu hình thay đổi sau đó, kế hoạch có thể không còn áp dụng được; Terraform có thể yêu cầu lập kế hoạch lại. Không nên tái sử dụng một file plan cũ trong môi trường đã thay đổi mà chưa kiểm tra tính hợp lệ.

## 13. Những hiểu lầm thường gặp

- **“-target chỉ thay đổi đúng một resource.”** Không đúng. Terraform có thể đưa các dependency cần thiết vào kế hoạch.
- **“Target một resource sẽ tự bao gồm tất cả resource phụ thuộc vào nó.”** Không đúng. Target chủ yếu kéo theo dependency cần thiết của đối tượng được chọn; các đối tượng độc lập hoặc downstream không tự động được bao gồm chỉ vì chúng liên quan về nghiệp vụ.
- **“Targeted plan đã kiểm tra toàn bộ module.”** Không đúng. Các thay đổi ngoài phạm vi được chọn có thể không xuất hiện.
- **“Có thể dùng -target cho mọi lần deploy để giảm thời gian.”** Không nên. Dùng thường xuyên làm giảm khả năng nhìn thấy tác động toàn cục và có thể che khuất vấn đề thiết kế.
- **“Target thay thế được depends_on.”** Không đúng. `depends_on` mô tả quan hệ thực thi trong cấu hình; `-target` chọn phạm vi cho một lần chạy CLI.
- **“Target sửa được state sai.”** Không đúng. Cần dùng quy trình import, state migration, refresh hoặc phục hồi phù hợp.
- **“Apply targeted plan xong là cấu hình đã đồng bộ.”** Không đúng. Cần chạy full plan sau đó để phát hiện thay đổi còn lại.
- **“Target bảo đảm ứng dụng hoạt động.”** Không đúng. Nó điều khiển phạm vi thao tác Terraform, không kiểm tra readiness hoặc chức năng ứng dụng.

## 14. Ghi nhớ

`-target` cho phép Terraform tập trung plan hoặc apply vào một resource hay module cùng các dependency cần thiết. Nó hữu ích trong xử lý sự cố, khôi phục hoặc một số bước đặc biệt có phạm vi rõ ràng. Dependency graph vẫn được áp dụng, nhưng các thay đổi ngoài phạm vi target có thể không xuất hiện trong targeted plan.

Không dùng target như quy trình triển khai thường ngày hoặc cách né các vấn đề cấu hình và state. Khi cần dùng, hãy xác định địa chỉ chính xác, kiểm tra backend/workspace, review targeted plan, apply có kiểm soát và chạy full plan ngay sau đó. Chỉ khi đã xem xét toàn bộ thay đổi còn lại, nhóm mới có thể kết luận cấu hình đã được đồng bộ theo trạng thái mong muốn.
